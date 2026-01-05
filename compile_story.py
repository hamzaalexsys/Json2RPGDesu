#!/usr/bin/env python3
"""
Simple script to compile a PDF/text into a playable story.json

Usage:
    python compile_story.py path/to/your/book.pdf
    python compile_story.py path/to/story.txt
    python compile_story.py --text "Your story text here..."
    python compile_story.py --text "..." --verbose  # For detailed logging

Checkpoint Control:
    python compile_story.py book.pdf --resume        # Resume from checkpoint
    python compile_story.py book.pdf --no-checkpoint # Disable checkpoints
    python compile_story.py --checkpoint-file path   # Resume from specific file
"""

import asyncio
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional


def setup_compiler_logging(verbose=False, log_file=None):
    """Set up logging for the compiler."""
    from compiler.logging_config import setup_logging
    
    level = "DEBUG" if verbose else "INFO"
    return setup_logging(level=level, log_file=log_file, verbose=verbose)


async def compile_story(
    input_path: Optional[str] = None,
    text: Optional[str] = None,
    output: str = "compiled_story.json",
    verbose: bool = False,
    resume: bool = False,
    no_checkpoint: bool = False,
    checkpoint_file: Optional[str] = None
):
    """Compile a story from PDF, text file, or direct text.
    
    Args:
        input_path: Path to PDF or text file
        text: Direct text input
        output: Output file name
        verbose: Enable verbose logging
        resume: Resume from checkpoint if available
        no_checkpoint: Disable checkpointing entirely
        checkpoint_file: Resume from specific checkpoint file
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
    
    orchestrator = Orchestrator(config=config)
    
    try:
        if text:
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
        
        # Always save the story if we have one (even with validation issues)
        output_path = Path(output)
        if result.get("story"):
            saved_path = orchestrator.save_story(result["story"], output_path.name, output_path.parent or Path("."))
        else:
            saved_path = None
        
        if result["success"]:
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
            
            print("=" * 60)
            print(f"\nTo test with the game engine, run:")
            print(f"   python main.py --story {saved_path}")
            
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
    parser.add_argument("--output", "-o", default="compiled_story.json", help="Output file name")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging (writes to compiler_log.txt)")
    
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
    
    if not args.input and not args.text:
        parser.print_help()
        return
    
    success = asyncio.run(compile_story(
        input_path=args.input,
        text=args.text,
        output=args.output,
        verbose=args.verbose,
        resume=args.resume,
        no_checkpoint=args.no_checkpoint,
        checkpoint_file=args.checkpoint_file
    ))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

