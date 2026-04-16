"""
Gradio web UI for the Social Media Scheduler.
Provides a browser-based interface for:
  - Uploading content
  - Editing captions and hashtags
  - Selecting platforms
  - Scheduling or posting immediately
  - Viewing logs

Install Gradio: pip install gradio
"""
import os
import sys
import yaml
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import gradio as gr

from src.utils.config import load_platform_config, load_schedule_config
from src.utils.content_loader import ContentItem
from src.utils.logger import setup_logger

logger = setup_logger("ui")

CONFIG_DIR = os.environ.get("CONFIG_DIR", "./config")
CONTENT_DIR = os.environ.get("CONTENT_DIR", "./content")


def post_now(file_obj, caption, hashtags_str, platforms_selected, title):
    """Handle immediate post from the UI."""
    if file_obj is None:
        return "Please upload a file first."

    try:
        from src.scheduler.poster import PostingOrchestrator

        platform_cfg = load_platform_config(CONFIG_DIR)
        orchestrator = PostingOrchestrator(platform_cfg=platform_cfg)

        file_path = file_obj.name
        ext = Path(file_path).suffix.lower()
        media_type = "video" if ext in {".mp4", ".mov", ".avi", ".mkv", ".webm"} else "image"

        hashtags = [t.strip().lstrip("#") for t in hashtags_str.split(",") if t.strip()]
        item = ContentItem(
            file_path=file_path,
            media_type=media_type,
            caption=caption,
            hashtags=hashtags,
            title=title or Path(file_path).stem.replace("_", " ").title(),
        )

        platforms = [p.lower() for p in platforms_selected]
        results = orchestrator.post_to_platforms(item, platforms)

        output_lines = ["**Posting Results:**\n"]
        for platform, result in results.items():
            status = result["status"]
            info = result.get("id") or result.get("error", "Unknown error")
            symbol = "✅" if status == "success" else "❌"
            output_lines.append(f"{symbol} **{platform}**: {info}")

        return "\n".join(output_lines)

    except Exception as e:
        logger.error(f"UI post error: {e}")
        return f"Error: {e}"


def get_schedule_yaml():
    """Load current schedule.yaml content for display/editing."""
    schedule_file = os.path.join(CONFIG_DIR, "schedule.yaml")
    if os.path.exists(schedule_file):
        with open(schedule_file, "r") as f:
            return f.read()
    return "# schedule.yaml not found"


def save_schedule_yaml(yaml_content):
    """Save edited schedule YAML back to disk."""
    try:
        yaml.safe_load(yaml_content)  # Validate YAML
        schedule_file = os.path.join(CONFIG_DIR, "schedule.yaml")
        with open(schedule_file, "w") as f:
            f.write(yaml_content)
        return "✅ Schedule saved successfully."
    except yaml.YAMLError as e:
        return f"❌ Invalid YAML: {e}"


def get_auth_status():
    """Return authentication status for all platforms."""
    try:
        platform_cfg = load_platform_config(CONFIG_DIR)
        from src.auth.token_store import TokenStore

        lines = []
        checks = [
            ("Facebook / Instagram", platform_cfg.get("meta", {}).get("token_file")),
            ("TikTok", platform_cfg.get("tiktok", {}).get("token_file")),
            ("YouTube", platform_cfg.get("youtube", {}).get("token_file")),
        ]
        for name, token_file in checks:
            if not token_file:
                lines.append(f"⚠️ {name}: not configured")
            elif TokenStore(token_file).has_tokens():
                lines.append(f"✅ {name}: authenticated")
            else:
                lines.append(f"❌ {name}: not authenticated")
        return "\n".join(lines)
    except Exception as e:
        return f"Error checking status: {e}"


def get_recent_logs(n_lines: int = 50):
    """Read the most recent log lines."""
    log_dir = "./logs"
    if not os.path.exists(log_dir):
        return "No logs yet."
    log_files = sorted(Path(log_dir).glob("*.log"), reverse=True)
    if not log_files:
        return "No log files found."
    with open(log_files[0], "r") as f:
        lines = f.readlines()
    return "".join(lines[-n_lines:])


def launch_ui(host: str = "0.0.0.0", port: int = 7860, share: bool = False):
    """Build and launch the Gradio interface."""

    with gr.Blocks(title="Social Media Scheduler", theme=gr.themes.Soft()) as demo:
        gr.Markdown("# 📱 Social Media Scheduler")
        gr.Markdown("Post to Facebook, Instagram, TikTok, and YouTube from one place.")

        with gr.Tabs():

            # ── Tab 1: Post Now ──────────────────────────────
            with gr.Tab("Post Now"):
                with gr.Row():
                    with gr.Column():
                        file_input = gr.File(
                            label="Upload Media (image or video)",
                            file_types=["image", "video"],
                        )
                        title_input = gr.Textbox(label="Title (YouTube)", placeholder="My awesome video")
                        caption_input = gr.Textbox(
                            label="Caption",
                            placeholder="Write your caption here...",
                            lines=4,
                        )
                        hashtags_input = gr.Textbox(
                            label="Hashtags (comma-separated)",
                            placeholder="travel, lifestyle, vlog",
                        )
                        platforms_input = gr.CheckboxGroup(
                            choices=["Facebook", "Instagram", "TikTok", "YouTube"],
                            value=["Facebook", "Instagram", "TikTok", "YouTube"],
                            label="Post to platforms",
                        )
                        post_btn = gr.Button("Post Now", variant="primary")

                    with gr.Column():
                        post_output = gr.Markdown(label="Result")

                post_btn.click(
                    fn=post_now,
                    inputs=[file_input, caption_input, hashtags_input, platforms_input, title_input],
                    outputs=post_output,
                )

            # ── Tab 2: Schedule Editor ───────────────────────
            with gr.Tab("Schedule"):
                gr.Markdown("Edit your `config/schedule.yaml` to manage posting schedules.")
                schedule_editor = gr.Code(
                    value=get_schedule_yaml(),
                    language="yaml",
                    label="schedule.yaml",
                    lines=30,
                )
                with gr.Row():
                    save_btn = gr.Button("Save Schedule", variant="primary")
                    reload_btn = gr.Button("Reload from Disk")
                save_status = gr.Textbox(label="Status", interactive=False)

                save_btn.click(fn=save_schedule_yaml, inputs=schedule_editor, outputs=save_status)
                reload_btn.click(fn=get_schedule_yaml, outputs=schedule_editor)

            # ── Tab 3: Auth Status ───────────────────────────
            with gr.Tab("Auth Status"):
                gr.Markdown("Authentication status for connected platforms.")
                status_output = gr.Textbox(
                    value=get_auth_status(), label="Platform Status", lines=6, interactive=False
                )
                refresh_btn = gr.Button("Refresh")
                refresh_btn.click(fn=get_auth_status, outputs=status_output)
                gr.Markdown(
                    "To authenticate a platform, run in your terminal:\n"
                    "```\npython main.py auth --platform facebook\n"
                    "python main.py auth --platform tiktok\n"
                    "python main.py auth --platform youtube\n```"
                )

            # ── Tab 4: Logs ─────────────────────────────────
            with gr.Tab("Logs"):
                logs_output = gr.Textbox(
                    value=get_recent_logs(),
                    label="Recent Log Entries",
                    lines=25,
                    interactive=False,
                )
                refresh_logs_btn = gr.Button("Refresh Logs")
                refresh_logs_btn.click(fn=get_recent_logs, outputs=logs_output)

    demo.launch(server_name=host, server_port=port, share=share)


if __name__ == "__main__":
    launch_ui()
