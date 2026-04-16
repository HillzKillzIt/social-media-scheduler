#!/usr/bin/env python3
"""
Social Media Scheduler — Main Entry Point
==========================================
Usage:
  python main.py run                          # Start the scheduler daemon
  python main.py auth --platform <name>       # Authenticate a platform
  python main.py auth --all                   # Authenticate all platforms
  python main.py post --platform <name> --file <path>  # Post immediately
  python main.py status                       # Show auth status for all platforms
  python main.py ui                           # Launch the web UI (Gradio)
"""
import argparse
import sys
import os

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(__file__))

from src.utils.config import load_platform_config, load_schedule_config
from src.utils.logger import setup_logger

logger = setup_logger("main")

CONFIG_DIR = os.environ.get("CONFIG_DIR", "./config")


def cmd_run(args):
    """Start the scheduling daemon."""
    from src.scheduler.engine import SchedulerEngine
    logger.info("Starting Social Media Scheduler...")
    engine = SchedulerEngine(config_dir=CONFIG_DIR)
    engine.run()


def cmd_auth(args):
    """Authenticate one or all platforms."""
    platform_cfg = load_platform_config(CONFIG_DIR)
    platforms = ["facebook", "instagram", "tiktok", "youtube"] if args.all else [args.platform]

    for platform in platforms:
        print(f"\n{'='*50}")
        print(f"  Authenticating: {platform.upper()}")
        print(f"{'='*50}")
        try:
            if platform in ("facebook", "instagram"):
                from src.auth.meta_auth import MetaAuthenticator
                meta = platform_cfg["meta"]
                auth = MetaAuthenticator(
                    app_id=meta["app_id"],
                    app_secret=meta["app_secret"],
                    token_file=meta["token_file"],
                )
                tokens = auth.authenticate(force=args.force)
                print(f"  ✓ Facebook Page ID: {tokens.get('page_id')}")
                print(f"  ✓ Instagram Account ID: {tokens.get('instagram_account_id') or 'Not linked'}")

            elif platform == "tiktok":
                from src.auth.tiktok_auth import TikTokAuthenticator
                tt = platform_cfg["tiktok"]
                auth = TikTokAuthenticator(
                    client_key=tt["client_key"],
                    client_secret=tt["client_secret"],
                    token_file=tt["token_file"],
                )
                tokens = auth.authenticate(force=args.force)
                print(f"  ✓ TikTok open_id: {tokens.get('open_id')}")

            elif platform == "youtube":
                from src.auth.youtube_auth import YouTubeAuthenticator
                yt = platform_cfg["youtube"]
                auth = YouTubeAuthenticator(
                    client_id=yt["client_id"],
                    client_secret=yt["client_secret"],
                    token_file=yt["token_file"],
                )
                creds = auth.authenticate(force=args.force)
                print(f"  ✓ YouTube credentials obtained")
            else:
                print(f"  ✗ Unknown platform: {platform}")

        except Exception as e:
            logger.error(f"Auth failed for {platform}: {e}")
            print(f"  ✗ Error: {e}")


def cmd_post(args):
    """Post a specific file immediately to specified platform(s)."""
    from src.utils.content_loader import scan_content_folder, ContentItem
    from src.scheduler.poster import PostingOrchestrator
    from pathlib import Path

    platform_cfg = load_platform_config(CONFIG_DIR)
    schedule_cfg = load_schedule_config(CONFIG_DIR)
    global_cfg = schedule_cfg.get("global", {})

    orchestrator = PostingOrchestrator(platform_cfg=platform_cfg)

    # If --file points to a single file, wrap it; if directory, scan it
    target = Path(args.file)
    if target.is_dir():
        items = scan_content_folder(str(target))
    else:
        items = scan_content_folder(str(target.parent))
        items = [i for i in items if i.file_path == str(target.resolve())]

    if not items:
        print(f"No valid media found at: {args.file}")
        sys.exit(1)

    platforms = args.platform.split(",") if args.platform else ["facebook", "instagram", "tiktok", "youtube"]
    results = orchestrator.post_to_platforms(items[0], platforms)

    print("\nPosting Results:")
    for platform, result in results.items():
        status = result["status"]
        info = result.get("id") or result.get("error")
        symbol = "✓" if status == "success" else "✗"
        print(f"  {symbol} {platform}: {info}")


def cmd_status(args):
    """Show authentication status for all platforms."""
    platform_cfg = load_platform_config(CONFIG_DIR)

    print("\nAuthentication Status")
    print("=" * 40)

    checks = [
        ("facebook / instagram", platform_cfg.get("meta", {}).get("token_file")),
        ("tiktok", platform_cfg.get("tiktok", {}).get("token_file")),
        ("youtube", platform_cfg.get("youtube", {}).get("token_file")),
    ]

    for name, token_file in checks:
        if not token_file:
            print(f"  ⚠  {name}: not configured")
            continue
        from src.auth.token_store import TokenStore
        store = TokenStore(token_file)
        if store.has_tokens():
            print(f"  ✓  {name}: authenticated")
        else:
            print(f"  ✗  {name}: not authenticated (run: python main.py auth --platform {name.split('/')[0].strip()})")


def cmd_ui(args):
    """Launch the Gradio web UI."""
    from ui.app import launch_ui
    launch_ui()


def main():
    parser = argparse.ArgumentParser(
        description="Social Media Scheduler — post to Facebook, Instagram, TikTok & YouTube",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    subparsers = parser.add_subparsers(dest="command")

    # run
    subparsers.add_parser("run", help="Start the scheduler daemon")

    # auth
    auth_parser = subparsers.add_parser("auth", help="Authenticate platforms")
    auth_group = auth_parser.add_mutually_exclusive_group(required=True)
    auth_group.add_argument("--platform", choices=["facebook", "instagram", "tiktok", "youtube"])
    auth_group.add_argument("--all", action="store_true", help="Authenticate all platforms")
    auth_parser.add_argument("--force", action="store_true", help="Force re-authentication")

    # post
    post_parser = subparsers.add_parser("post", help="Post a file immediately")
    post_parser.add_argument("--file", required=True, help="Path to media file or folder")
    post_parser.add_argument("--platform", help="Comma-separated platforms (default: all)")

    # status
    subparsers.add_parser("status", help="Show authentication status")

    # ui
    subparsers.add_parser("ui", help="Launch web UI")

    args = parser.parse_args()

    if args.command == "run":
        cmd_run(args)
    elif args.command == "auth":
        cmd_auth(args)
    elif args.command == "post":
        cmd_post(args)
    elif args.command == "status":
        cmd_status(args)
    elif args.command == "ui":
        cmd_ui(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
