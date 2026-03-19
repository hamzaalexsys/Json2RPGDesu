#!/usr/bin/env python3
"""
Simple script to compile a PDF/text into a playable story.json

Usage:
    python compile_story.py path/to/your/book.pdf
    python compile_story.py path/to/story.txt
    python compile_story.py --text "Your story text here..."
    python compile_story.py --text "..." --verbose  # For detailed logging
    python compile_story.py --story-json output/story.json --target renpy

Checkpoint Control:
    python compile_story.py book.pdf --resume        # Resume from checkpoint
    python compile_story.py book.pdf --no-checkpoint # Disable checkpoints
    python compile_story.py --checkpoint-file path   # Resume from specific file
"""

import asyncio
import sys
import argparse
import json
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_compiler_logging(verbose=False, log_file=None):
    """Set up logging for the compiler."""
    from compiler.logging_config import setup_logging
    
    level = "DEBUG" if verbose else "INFO"
    return setup_logging(level=level, log_file=log_file, verbose=verbose)


def _load_story_json(story_json_path: str | Path) -> dict:
    """Load an existing canonical story JSON file."""
    story_path = Path(story_json_path)
    return json.loads(story_path.read_text(encoding="utf-8"))


def _save_story_json(story: dict, output: str | Path) -> Path:
    """Save a canonical story JSON payload without needing the orchestrator."""
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    story_to_save = json.loads(json.dumps(story))
    config = story_to_save.get("config", {})
    if isinstance(config, dict):
        manifest_ref = config.get("asset_manifest_path")
        if isinstance(manifest_ref, str) and manifest_ref.strip():
            manifest_path = Path(manifest_ref)
            candidates = [
                output_path.parent / manifest_path,
                output_path.parent / manifest_path.name,
                manifest_path,
            ]
            resolved_manifest = next((candidate for candidate in candidates if candidate.exists()), None)
            if resolved_manifest is not None:
                config["asset_manifest_path"] = resolved_manifest.relative_to(output_path.parent).as_posix()
    output_path.write_text(
        json.dumps(story_to_save, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path


def _story_stats(story: dict) -> dict:
    """Derive lightweight stats from a canonical story payload."""
    scenes = [
        scene_id
        for scene_id, scene in story.items()
        if scene_id != "config" and isinstance(scene, dict)
    ]
    return {
        "scene_count": len(scenes),
        "total_scenes": len(scenes),
        "entity_count": 0,
        "relationship_count": 0,
        "duration_seconds": 0.0,
    }


def _validate_live_image_manifest(story: dict, story_path: Optional[str | Path] = None) -> Optional[str]:
    """Validate that a story's asset manifest confirms all required image assets are live."""
    config = story.get("config", {})
    if not isinstance(config, dict):
        return "Live image asset validation failed: story config is missing."

    manifest_ref = config.get("asset_manifest_path")
    if not isinstance(manifest_ref, str) or not manifest_ref.strip():
        return "Live image asset validation failed: asset manifest path is missing."

    manifest_path = Path(manifest_ref)
    if not manifest_path.is_absolute():
        if story_path is None:
            return "Live image asset validation failed: asset manifest path is relative but the source story path is unknown."
        source_dir = Path(story_path).resolve().parent
        candidates = [
            source_dir / manifest_path,
            source_dir / manifest_path.name,
            manifest_path,
        ]
        manifest_path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])

    if not manifest_path.exists():
        return f"Live image asset validation failed: asset manifest not found at {manifest_path}."

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return f"Live image asset validation failed: could not read asset manifest ({exc})."

    if manifest.get("all_image_assets_live"):
        return None

    missing = manifest.get("missing_image_keys", []) or []
    non_live = manifest.get("non_live_image_keys", []) or []
    if missing:
        return (
            "Live image asset validation failed: missing required image assets: "
            + ", ".join(sorted(str(item) for item in missing))
        )
    if non_live:
        return (
            "Live image asset validation failed: non-live image assets detected: "
            + ", ".join(sorted(str(item) for item in non_live))
        )
    if manifest.get("used_placeholder_images"):
        return "Live image asset validation failed: placeholder image assets were detected."
    return "Live image asset validation failed: asset manifest did not confirm live image coverage."


def _print_renpy_failures(renpy_checks) -> None:
    """Print captured Ren'Py CLI output when checks fail."""
    failed_checks = [
        (action, completed)
        for action, completed in renpy_checks
        if completed.returncode != 0
    ]
    if not failed_checks:
        return

    print("")
    print("Ren'Py check output:")
    for action, completed in failed_checks:
        print(f"   - {action}: exit {completed.returncode}")
        detail = (completed.stderr or completed.stdout or "").strip()
        if not detail:
            continue
        for line in detail.splitlines()[:12]:
            print(f"     {line}")


async def compile_story(
    input_path: Optional[str] = None,
    text: Optional[str] = None,
    story_json: Optional[str] = None,
    output: str = "compiled_story.json",
    verbose: bool = False,
    resume: bool = False,
    no_checkpoint: bool = False,
    checkpoint_file: Optional[str] = None,
    target: str = "json",
    renpy_sdk: Optional[str] = None,
    renpy_out: Optional[str] = None,
    build_windows: bool = False,
    playtest: bool = False,
    run_renpy_test: bool = False,
    require_live_images: bool = False,
):
    """Compile a story from PDF, text file, or direct text.
    
    Args:
        input_path: Path to PDF or text file
        text: Direct text input
        story_json: Existing canonical story.json to export/repackage
        output: Output file name
        verbose: Enable verbose logging
        resume: Resume from checkpoint if available
        no_checkpoint: Disable checkpointing entirely
        checkpoint_file: Resume from specific checkpoint file
        target: Output target (json, renpy, both)
        renpy_sdk: Optional Ren'Py SDK root override
        renpy_out: Optional Ren'Py project output directory override
        build_windows: Build a Windows Ren'Py distribution after export
        playtest: Run Ren'Py lint/compile after export
        run_renpy_test: Also run the Ren'Py test command (may be interactive/long-running)
        require_live_images: Fail the compile if any generated image asset is still a placeholder
    """
    # Set up logging first
    log_file = Path("compiler_log.txt") if verbose else None
    setup_compiler_logging(verbose=verbose, log_file=log_file)
    
    from compiler.orchestrator import Orchestrator
    from compiler.config import get_config
    from compiler.logging_config import get_logger
    
    logger = get_logger("compile_story")
    
    print("=" * 60)
    print("NARRATIVE-TO-ENGINE COMPILER")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("")
    
    if verbose:
        print(f"[INFO] Verbose logging enabled - also writing to {log_file}")
        print("")
    
    # Configure checkpoint settings based on CLI flags
    config = get_config()
    if renpy_sdk:
        config.renpy.sdk_path = Path(renpy_sdk)
    if renpy_out:
        config.renpy.projects_dir = Path(renpy_out)
    if require_live_images:
        config.image_gen.require_live_images = True
    
    if no_checkpoint:
        config.checkpoint.enabled = False
        logger.info("Checkpoints disabled (--no-checkpoint)")
    else:
        config.checkpoint.enabled = True
        config.checkpoint.explicit_resume = resume
        if checkpoint_file:
            config.checkpoint.explicit_checkpoint_file = Path(checkpoint_file)
            logger.info(f"Using explicit checkpoint file: {checkpoint_file}")
        elif resume:
            logger.info("Resume mode enabled (--resume)")
    
    orchestrator = Orchestrator(config=config) if not story_json else None
    
    try:
        source_story_path: Optional[Path] = None
        if story_json:
            story_path = Path(story_json)
            if not story_path.exists():
                logger.error(f"Story JSON not found: {story_json}")
                return False

            logger.info(f"Loading canonical story JSON: {story_path.name}")
            loaded_story = _load_story_json(story_path)
            source_story_path = story_path.resolve()
            result = {
                "success": True,
                "story": loaded_story,
                "stats": _story_stats(loaded_story),
                "issues": [],
                "warnings": [],
            }
        elif text:
            logger.info(f"Compiling from text input ({len(text)} characters)")
            # Use a hash-based name for direct text input
            import hashlib
            text_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()[:8]
            source_name = f"text_input_{text_hash}"
            result = await orchestrator.compile_text(text, source_filename=source_name)
        elif input_path:
            input_file = Path(input_path)
            if not input_file.exists():
                logger.error(f"File not found: {input_path}")
                return False
            
            if input_file.suffix.lower() == '.pdf':
                logger.info(f"Compiling PDF: {input_file.name}")
                result = await orchestrator.compile_pdf(input_file)
            else:
                logger.info(f"Compiling text file: {input_file.name}")
                text_content = input_file.read_text(encoding='utf-8')
                logger.debug(f"Read {len(text_content)} characters from file")
                # Pass the filename for checkpoint tracking
                result = await orchestrator.compile_text(text_content, source_filename=input_file.name)
        else:
            logger.error("No input provided!")
            return False
        
        print("")
        print("=" * 60)
        
        renpy_result = None
        renpy_checks = []
        live_image_validation_error = None

        if require_live_images:
            if story_json and result.get("story"):
                live_image_validation_error = _validate_live_image_manifest(
                    result["story"],
                    source_story_path,
                )
            elif orchestrator is not None and getattr(orchestrator, "_generated_asset_manifest", None) is not None:
                manifest = orchestrator._generated_asset_manifest
                if manifest is not None and not manifest.all_image_assets_live:
                    missing = getattr(manifest, "missing_image_keys", []) or []
                    non_live = getattr(manifest, "non_live_image_keys", []) or []
                    if missing:
                        live_image_validation_error = (
                            "Live image asset validation failed: missing required image assets: "
                            + ", ".join(sorted(str(item) for item in missing))
                        )
                    elif non_live:
                        live_image_validation_error = (
                            "Live image asset validation failed: non-live image assets detected: "
                            + ", ".join(sorted(str(item) for item in non_live))
                        )
                    else:
                        live_image_validation_error = (
                            "Live image asset validation failed: asset manifest did not confirm live image coverage."
                        )

            if live_image_validation_error:
                logger.error(live_image_validation_error)
                result["success"] = False
                result.setdefault("issues", []).append(
                    {
                        "type": "asset_validation",
                        "scene_id": "<assets>",
                        "message": live_image_validation_error,
                        "auto_fixable": False,
                    }
                )

        # Always save the story if we have one (even with validation issues)
        output_path = Path(output)
        if result.get("story"):
            if orchestrator is not None:
                saved_path = orchestrator.save_story(
                    result["story"],
                    output_path.name,
                    output_path.parent or Path("."),
                )
                source_story_path = saved_path.resolve()
            else:
                saved_path = _save_story_json(result["story"], output_path)
                source_story_path = saved_path.resolve()

            if target in {"renpy", "both"} and not live_image_validation_error:
                from compiler.exporters import RenPyExporter

                if not config.renpy.configured:
                    logger.error("Ren'Py export requested but RENPY_SDK_PATH is not configured.")
                    return False

                exporter = RenPyExporter(sdk_path=config.renpy.sdk_path)
                renpy_result = exporter.export_story(
                    story=result["story"],
                    output_dir=config.renpy.projects_dir,
                    project_name=result["story"].get("config", {}).get("title") or output_path.stem,
                    clean=True,
                    source_story_path=source_story_path,
                )

                logger.info(f"Exported Ren'Py project to {renpy_result.project_dir}")

                if playtest:
                    actions = ["lint", "compile"]
                    if run_renpy_test:
                        actions.append("test")

                    for action in actions:
                        completed = exporter.run_cli(
                            renpy_result.project_dir,
                            action,
                            check=False,
                            capture_output=True,
                        )
                        renpy_checks.append((action, completed))
                        if completed.returncode != 0:
                            logger.warning(f"Ren'Py {action} returned {completed.returncode}")

                if build_windows:
                    dist_dir_path = Path(config.renpy.dist_dir).resolve()
                    removed_artifacts = exporter.cleanup_distribution_artifacts(
                        renpy_result.project_dir,
                        dist_dir_path,
                    )
                    if removed_artifacts:
                        logger.info(
                            "Removed stale Ren'Py distribution artifacts: "
                            + ", ".join(path.name for path in removed_artifacts)
                        )
                    completed = exporter.run_cli(
                        renpy_result.project_dir,
                        "distribute",
                        extra_args=[
                            "--destination",
                            str(dist_dir_path),
                            "--package",
                            "pc",
                            "--no-update",
                        ],
                        check=False,
                        capture_output=True,
                    )
                    built_artifacts = exporter.find_distribution_artifacts(
                        renpy_result.project_dir,
                        dist_dir_path,
                    )
                    if completed.returncode == 0 and not built_artifacts:
                        completed = subprocess.CompletedProcess(
                            completed.args,
                            1,
                            stdout=completed.stdout,
                            stderr=(
                                (completed.stderr or "")
                                + "\nRen'Py distribute reported success but no fresh distribution artifacts were created."
                            ).strip(),
                        )
                    renpy_checks.append(("distribute", completed))
                    if completed.returncode != 0:
                        logger.warning(f"Ren'Py distribute returned {completed.returncode}")
            elif target in {"renpy", "both"} and live_image_validation_error:
                logger.error("Skipping Ren'Py export because live image validation failed.")
        else:
            saved_path = None
        
        renpy_ok = all(completed.returncode == 0 for _, completed in renpy_checks)

        if result["success"] and renpy_ok:
            print("[SUCCESS] COMPILATION SUCCESSFUL!")
            print("=" * 60)
            print(f"Output file: {saved_path}")
            print(f"Statistics:")
            print(f"   - Scenes: {result['stats'].get('scene_count', result['stats'].get('total_scenes', 0))}")
            print(f"   - Entities: {result['stats'].get('entity_count', 0)}")
            print(f"   - Relationships: {result['stats'].get('relationship_count', 0)}")
            print(f"   - Duration: {result['stats'].get('duration_seconds', 0):.1f}s")
            
            if result.get("warnings"):
                print(f"   - Warnings: {len(result['warnings'])}")
            
            if result.get("issues"):
                print(f"   - Remaining issues: {len(result['issues'])}")
            if renpy_result:
                print(f"   - Ren'Py project: {renpy_result.project_dir}")
                if renpy_checks:
                    for action, completed in renpy_checks:
                        print(f"   - Ren'Py {action}: exit {completed.returncode}")
            
            print("=" * 60)
            print(f"\nTo test with the game engine, run:")
            print(f"   python main.py --story {saved_path}")
            if renpy_result:
                print(f"\nTo inspect the Ren'Py project:")
                print(f"   {renpy_result.project_dir}")
            
            if verbose and log_file:
                print(f"\nFull log written to: {log_file}")
            
            return True
        else:
            print("[WARNING] COMPILATION COMPLETED WITH ISSUES!")
            print("=" * 60)
            if saved_path:
                print(f"Output file: {saved_path} (saved despite validation issues)")
                print(f"Statistics:")
                print(f"   - Scenes: {result['stats'].get('scene_count', result['stats'].get('total_scenes', 0))}")
                print(f"   - Entities: {result['stats'].get('entity_count', 0)}")
                print(f"   - Relationships: {result['stats'].get('relationship_count', 0)}")
                print(f"   - Duration: {result['stats'].get('duration_seconds', 0):.1f}s")
            print("")
            print("Validation issues found:")
            for issue in result.get("issues", [])[:10]:
                issue_type = issue.get('type', 'ERROR')
                issue_msg = issue.get('message', 'Unknown error')
                scene_id = issue.get('scene_id', 'unknown')
                print(f"   - [{issue_type}] Scene '{scene_id}': {issue_msg}")
            
            if len(result.get("issues", [])) > 10:
                print(f"   ... and {len(result['issues']) - 10} more issues")
            
            if saved_path:
                print("")
                print(f"Story was saved. You can still try to play it:")
                print(f"   python main.py --story {saved_path}")
                if renpy_result:
                    print(f"   Ren'Py project: {renpy_result.project_dir}")
                _print_renpy_failures(renpy_checks)
            
            return False
            
    except Exception as e:
        logger.exception(f"Error during compilation: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Compile PDF/text to story.json for the game engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  python compile_story.py book.pdf
  python compile_story.py story.txt -o my_story.json
  python compile_story.py --text "Once upon a time..."
  python compile_story.py book.pdf --verbose  # Detailed logging

CHECKPOINT CONTROL:
  python compile_story.py book.pdf --resume
      Resume from checkpoint (if one exists for this source)
  
  python compile_story.py book.pdf --no-checkpoint
      Disable checkpointing entirely (no save or resume)
  
  python compile_story.py book.pdf --checkpoint-file output/checkpoints/checkpoint_abc123.json
      Resume from a specific checkpoint file (ignores source matching)

NOTE: Each source file gets its own checkpoint. Checkpoints are saved
      automatically but resume requires --resume flag to prevent
      accidentally resuming from a different book's checkpoint.
"""
    )
    parser.add_argument("input", nargs="?", help="Path to PDF or text file")
    parser.add_argument("--text", "-t", help="Direct text input")
    parser.add_argument("--story-json", help="Existing canonical story.json to export or repackage")
    parser.add_argument("--output", "-o", default="compiled_story.json", help="Output file name")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging (writes to compiler_log.txt)")
    parser.add_argument(
        "--target",
        choices=["json", "renpy", "both"],
        default="json",
        help="Output target (default: json)",
    )
    parser.add_argument("--renpy-sdk", help="Path to the Ren'Py SDK root")
    parser.add_argument("--renpy-out", help="Directory to place generated Ren'Py projects")
    parser.add_argument("--build-windows", action="store_true", help="Build a Windows Ren'Py distribution after export")
    parser.add_argument("--playtest", action="store_true", help="Run Ren'Py lint and compile after export")
    parser.add_argument("--run-renpy-test", action="store_true", help="Also run the Ren'Py test command after export (may be interactive)")
    parser.add_argument("--require-live-images", action="store_true", help="Fail if generated image assets are placeholders instead of live provider output")
    
    # Checkpoint control arguments
    checkpoint_group = parser.add_argument_group("Checkpoint Control")
    checkpoint_group.add_argument(
        "--resume", "-r",
        action="store_true",
        help="Resume from checkpoint if one exists for this source"
    )
    checkpoint_group.add_argument(
        "--no-checkpoint",
        action="store_true",
        help="Disable checkpointing entirely (no save or resume)"
    )
    checkpoint_group.add_argument(
        "--checkpoint-file",
        metavar="FILE",
        help="Resume from a specific checkpoint file (ignores source matching)"
    )
    
    args = parser.parse_args()
    
    # Validate checkpoint arguments
    if args.resume and args.no_checkpoint:
        parser.error("Cannot use --resume with --no-checkpoint")
    if args.checkpoint_file and args.no_checkpoint:
        parser.error("Cannot use --checkpoint-file with --no-checkpoint")
    
    if sum(bool(value) for value in [args.input, args.text, args.story_json]) == 0:
        parser.print_help()
        return
    if sum(bool(value) for value in [args.input, args.text, args.story_json]) > 1:
        parser.error("Use only one of: positional input, --text, or --story-json")
    
    success = asyncio.run(compile_story(
        input_path=args.input,
        text=args.text,
        story_json=args.story_json,
        output=args.output,
        verbose=args.verbose,
        resume=args.resume,
        no_checkpoint=args.no_checkpoint,
        checkpoint_file=args.checkpoint_file,
        target=args.target,
        renpy_sdk=args.renpy_sdk,
        renpy_out=args.renpy_out,
        build_windows=args.build_windows,
        playtest=args.playtest,
        run_renpy_test=args.run_renpy_test,
        require_live_images=args.require_live_images,
    ))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
