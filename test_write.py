#!/usr/bin/env python3
# TEST MARKER - This is a test

import argparse

def setup_argparse() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    
    compile_parser = subparsers.add_parser("compile", help="Compile PDF/text to story JSON")
    compile_parser.add_argument("--image-generation", type=str, choices=["on", "off", "placeholder"], default="on", help="Image generation mode")
    compile_parser.add_argument("--audio-generation", type=str, choices=["on", "off", "placeholder"], default="placeholder", help="Audio generation mode")
    compile_parser.add_argument("--no-assets", action="store_true", help="Disable both image and audio generation")
    
    return parser

def main():
    parser = setup_argparse()
    args = parser.parse_args()
    print(f'Command: {args.command}')
    if hasattr(args, 'image_generation'):
        print(f'Image generation: {args.image_generation}')
    if hasattr(args, 'audio_generation'):
        print(f'Audio generation: {args.audio_generation}')
    if hasattr(args, 'no_assets'):
        print(f'No assets: {args.no_assets}')

if __name__ == "__main__":
    main()
