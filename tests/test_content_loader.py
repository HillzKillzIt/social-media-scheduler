"""Tests for the content loader utility."""
import json
import os
import tempfile
import pytest
from src.utils.content_loader import scan_content_folder, ContentItem


@pytest.fixture
def content_dir(tmp_path):
    """Create a temp content directory with sample files."""
    # Video with JSON caption
    video = tmp_path / "promo.mp4"
    video.write_bytes(b"fake video data")
    caption = tmp_path / "promo.json"
    caption.write_text(json.dumps({
        "caption": "Check out our promo!",
        "hashtags": ["sale", "deals"],
        "title": "Summer Promo 2026",
    }))

    # Image with TXT caption
    img = tmp_path / "photo.jpg"
    img.write_bytes(b"fake image data")
    img_caption = tmp_path / "photo.txt"
    img_caption.write_text("A great photo from our trip.")

    # File with no caption
    no_caption = tmp_path / "uncaptioned.png"
    no_caption.write_bytes(b"fake png")

    # Non-media file (should be ignored)
    other = tmp_path / "notes.txt"
    other.write_text("ignore me")

    return tmp_path


def test_scan_finds_media_files(content_dir):
    items = scan_content_folder(str(content_dir))
    names = [os.path.basename(i.file_path) for i in items]
    assert "promo.mp4" in names
    assert "photo.jpg" in names
    assert "uncaptioned.png" in names
    assert "notes.txt" not in names


def test_scan_loads_json_caption(content_dir):
    items = scan_content_folder(str(content_dir))
    video = next(i for i in items if "promo.mp4" in i.file_path)
    assert video.caption == "Check out our promo!"
    assert video.hashtags == ["sale", "deals"]
    assert video.title == "Summer Promo 2026"
    assert video.media_type == "video"


def test_scan_loads_txt_caption(content_dir):
    items = scan_content_folder(str(content_dir))
    photo = next(i for i in items if "photo.jpg" in i.file_path)
    assert photo.caption == "A great photo from our trip."
    assert photo.media_type == "image"


def test_full_caption_appends_hashtags():
    item = ContentItem(
        file_path="/tmp/test.mp4",
        media_type="video",
        caption="Great content",
        hashtags=["fun", "life"],
    )
    assert "#fun" in item.full_caption
    assert "#life" in item.full_caption
    assert "Great content" in item.full_caption


def test_scan_nonexistent_folder():
    with pytest.raises(FileNotFoundError):
        scan_content_folder("/nonexistent/folder")
