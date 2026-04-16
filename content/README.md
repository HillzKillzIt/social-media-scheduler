# Content Folder

Place your media files here. For each media file, create a companion caption file with the same base name.

## Supported Media Formats

| Type   | Extensions                         |
|--------|------------------------------------|
| Video  | `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm` |
| Image  | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp` |

## Caption Files

### Option 1 — Plain text (`.txt`)
```
my_video.mp4
my_video.txt    ← caption text goes here
```

The `.txt` file contains just your caption text.

### Option 2 — JSON (`.json`) — recommended
```json
{
  "caption": "Check out this amazing sunset I captured in Miami! 🌅",
  "title": "Miami Sunset 4K",
  "hashtags": ["sunset", "miami", "travel", "nature"],
  "metadata": {
    "category_id": "19"
  }
}
```

### Thumbnails
For YouTube thumbnails, place an image named `<video_name>_thumb.jpg` next to the video:
```
my_video.mp4
my_video_thumb.jpg
```

## Example Structure

```
content/
  beach_video.mp4
  beach_video.json
  beach_video_thumb.jpg
  product_photo.jpg
  product_photo.txt
```
