#!/usr/bin/env python3
"""
Narrative-to-Engine Compiler - Main Entry Point

Converts PDF/text narratives into playable JSON files for the Json2RPGDesu game engine.

Usage:
    python -m compiler.main compile input.pdf -o story.json
    python -m compiler.main compile --text "Story content..." -o story.json
    python -m compiler.main validate story.json
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Optional

from compiler.config import get_config, set_config, CompilerConfig
from compiler.orchestrator import Orchestrator
from compiler.stitcher import StoryAssembler, StoryOptimizer
from compiler.schemas.validators import validate_story_json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def setup_argparse() -> argparse.ArgumentParser:
    """Set up command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Narrative-to-Engine Compiler for Json2RPGDesu",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Compile a PDF into a story
    python -m compiler.main compile book.pdf -o story.json
    
    # Compile text directly
    python -m compiler.main compile --text "Once upon a time..." -o story.json
    
    # Validate an existing story file
    python -m compiler.main validate story.json
    
    # Optimize an existing story
    python -m compiler.main optimize story.json -o optimized_story.json
"""
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Compile command
    compile_parser = subparsers.add_parser("compile", help="Compile PDF/text to story JSON")
    compile_parser.add_argument(
        "input",
        nargs="?",
        help="Input PDF file path"
    )
    compile_parser.add_argument(
        "--text",
        type=str,
        help="Direct text input instead of PDF"
    )
    compile_parser.add_argument(
        "-o", "--output",
        type=str,
        default="story.json",
        help="Output JSON file path (default: story.json)"
    )
    compile_parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    compile_parser.add_argument(
        "--no-optimize",
        action="store_true",
        help="Skip optimization step"
    )
    
    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate a story JSON file")
    validate_parser.add_argument(
        "input",
        help="Story JSON file to validate"
    )
    validate_parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed validation output"
    )
    
    # Optimize command
    optimize_parser = subparsers.add_parser("optimize", help="Optimize an existing story")
    optimize_parser.add_argument(
        "input",
        help="Story JSON file to optimize"
    )
    optimize_parser.add_argument(
        "-o", "--output",
        type=str,
        help="Output file path (default: overwrites input)"
    )
    optimize_parser.add_argument(
        "--remove-unreachable",
        action="store_true",
        default=True,
        help="Remove unreachable scenes"
    )
    
    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show story statistics")
    stats_parser.add_argument(
        "input",
        help="Story JSON file to analyze"
    )
    
    return parser


async def compile_command(args) -> int:
    """Handle the compile command."""
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    orchestrator = Orchestrator()
    
    try:
        if args.text:
            logger.info("Compiling from text input...")
            result = await orchestrator.compile_text(args.text)
        elif args.input:
            input_path = Path(args.input)
            if not input_path.exists():
                logger.error(f"Input file not found: {input_path}")
                return 1
            
            if input_path.suffix.lower() == '.pdf':
                logger.info(f"Compiling PDF: {input_path}")
                result = await orchestrator.compile_pdf(input_path)
            else:
                logger.info(f"Compiling text file: {input_path}")
                text = input_path.read_text(encoding='utf-8')
                result = await orchestrator.compile_text(text)
        else:
            logger.error("No input provided. Use --text or provide a file path.")
            return 1
        
        if result["success"]:
            # Save the story
            output_path = Path(args.output)
            orchestrator.save_story(result["story"], output_path.name, output_path.parent)
            
            logger.info(f"✓ Compilation successful!")
            logger.info(f"  Output: {output_path}")
            logger.info(f"  Scenes: {result['stats'].get('total_scenes', 0)}")
            logger.info(f"  Duration: {result['stats'].get('duration_seconds', 0):.2f}s")
            
            if result.get("warnings"):
                logger.warning(f"  Warnings: {len(result['warnings'])}")
            
            return 0
        else:
            logger.error("✗ Compilation failed!")
            for issue in result.get("issues", [])[:5]:
                logger.error(f"  - {issue.get('message', 'Unknown error')}")
            return 1
            
    except Exception as e:
        logger.exception(f"Compilation error: {e}")
        return 1


def validate_command(args) -> int:
    """Handle the validate command."""
    input_path = Path(args.input)
    
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return 1
    
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            story_data = json.load(f)
        
        result = validate_story_json(story_data)
        
        if result.is_valid:
            logger.info(f"✓ Story is valid!")
            logger.info(f"  Scenes: {result.stats.get('total_scenes', 0)}")
            logger.info(f"  Choices: {result.stats.get('total_choices', 0)}")
            
            if result.warning_count > 0:
                logger.warning(f"  Warnings: {result.warning_count}")
                if args.verbose:
                    for warning in result.get_warnings():
                        logger.warning(f"    - [{warning.scene_id}] {warning.message}")
            
            return 0
        else:
            logger.error(f"✗ Validation failed!")
            logger.error(f"  Errors: {result.error_count}")
            logger.error(f"  Warnings: {result.warning_count}")
            
            for error in result.get_errors()[:10]:
                logger.error(f"  - [{error.scene_id}] {error.message}")
            
            if args.verbose and len(result.get_errors()) > 10:
                logger.error(f"  ... and {len(result.get_errors()) - 10} more errors")
            
            return 1
            
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON: {e}")
        return 1
    except Exception as e:
        logger.exception(f"Validation error: {e}")
        return 1


def optimize_command(args) -> int:
    """Handle the optimize command."""
    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else input_path
    
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return 1
    
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            story_data = json.load(f)
        
        optimizer = StoryOptimizer()
        
        # Get stats before
        before_stats = optimizer.get_story_stats(story_data)
        
        # Optimize
        optimized = optimizer.optimize(
            story_data,
            remove_unreachable=args.remove_unreachable
        )
        
        # Get stats after
        after_stats = optimizer.get_story_stats(optimized)
        
        # Save
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(optimized, f, indent=4, ensure_ascii=False)
        
        logger.info(f"✓ Optimization complete!")
        logger.info(f"  Output: {output_path}")
        logger.info(f"  Scenes: {before_stats['total_scenes']} → {after_stats['total_scenes']}")
        
        removed = before_stats['total_scenes'] - after_stats['total_scenes']
        if removed > 0:
            logger.info(f"  Removed: {removed} unreachable scenes")
        
        return 0
        
    except Exception as e:
        logger.exception(f"Optimization error: {e}")
        return 1


def stats_command(args) -> int:
    """Handle the stats command."""
    input_path = Path(args.input)
    
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return 1
    
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            story_data = json.load(f)
        
        optimizer = StoryOptimizer()
        stats = optimizer.get_story_stats(story_data)
        difficulty = optimizer.analyze_difficulty(story_data)
        
        print("\n" + "=" * 50)
        print(f"STORY STATISTICS: {input_path.name}")
        print("=" * 50)
        print(f"Total Scenes:           {stats['total_scenes']}")
        print(f"Total Choices:          {stats['total_choices']}")
        print(f"Avg Choices/Scene:      {stats['avg_choices_per_scene']}")
        print(f"Combat Scenes:          {stats['combat_scenes']}")
        print(f"Voting Scenes:          {stats['voting_scenes']}")
        print(f"Dialogue Scenes:        {stats['dialogue_scenes']}")
        print(f"Has Start Scene:        {'Yes' if stats['has_start'] else 'No'}")
        print(f"Color Config:           {stats['config_colors']} colors")
        
        if difficulty['combat_count'] > 0:
            print("\n" + "-" * 50)
            print("COMBAT ANALYSIS")
            print("-" * 50)
            print(f"Combat Encounters:      {difficulty['combat_count']}")
            print(f"Avg Difficulty:         {difficulty['avg_difficulty']:.1f}")
            print(f"Min Difficulty:         {difficulty['min_difficulty']:.1f}")
            print(f"Max Difficulty:         {difficulty['max_difficulty']:.1f}")
        
        print("=" * 50 + "\n")
        
        return 0
        
    except Exception as e:
        logger.exception(f"Stats error: {e}")
        return 1


def main() -> int:
    """Main entry point."""
    parser = setup_argparse()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    if args.command == "compile":
        return asyncio.run(compile_command(args))
    elif args.command == "validate":
        return validate_command(args)
    elif args.command == "optimize":
        return optimize_command(args)
    elif args.command == "stats":
        return stats_command(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())

