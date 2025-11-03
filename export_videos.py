#!/usr/bin/env python3
"""
Export videos from Photos library using osxphotos
This is a more reliable alternative to AppleScript
"""

import os
import sys
import osxphotos
from pathlib import Path
import logging

# Try to import dropbox, make it optional
try:
    import dropbox
    from dropbox.exceptions import ApiError, AuthError
    DROPBOX_AVAILABLE = True
except ImportError:
    DROPBOX_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("Dropbox library not installed. Install with: pip install dropbox")

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# Configuration
OUTPUT_FOLDER = "/Users/tim/Dropbox/iCloud-Photos/exported"
LOG_FILE = Path(OUTPUT_FOLDER) / "exported_videos.log"

# Dropbox configuration
DROPBOX_ENABLED = True  # Set to False to disable Dropbox uploads
DROPBOX_ACCESS_TOKEN = os.getenv("DROPBOX_ACCESS_TOKEN", "")  # Get from environment or set here
DROPBOX_UPLOAD_PATH = "/iCloud-Photos/exported"  # Dropbox path to upload to

def load_exported_ids():
    """Load list of already exported video IDs from log file"""
    exported_ids = set()
    if LOG_FILE.exists():
        with open(LOG_FILE, 'r') as f:
            for line in f:
                line = line.strip()
                if line:
                    exported_ids.add(line)
    return exported_ids

def save_exported_id(video_id):
    """Append video ID to log file"""
    with open(LOG_FILE, 'a') as f:
        f.write(f"{video_id}\n")

def upload_to_dropbox(file_path, dropbox_path):
    """Upload a file to Dropbox"""
    if not DROPBOX_AVAILABLE:
        logger.error("Dropbox library not available. Install with: pip install dropbox")
        return False
    
    if not DROPBOX_ACCESS_TOKEN:
        logger.error("Dropbox access token not configured. Set DROPBOX_ACCESS_TOKEN environment variable.")
        return False
    
    try:
        dbx = dropbox.Dropbox(DROPBOX_ACCESS_TOKEN)
        
        # Check if file exists
        if not os.path.exists(file_path):
            logger.error(f"File does not exist: {file_path}")
            return False
        
        file_size = os.path.getsize(file_path)
        logger.info(f"  -> Uploading to Dropbox: {dropbox_path} ({file_size:,} bytes)")
        
        # For files larger than 150MB, use upload session
        CHUNK_SIZE = 4 * 1024 * 1024  # 4MB chunks
        if file_size <= 150 * 1024 * 1024:  # Files <= 150MB
            with open(file_path, 'rb') as f:
                dbx.files_upload(f.read(), dropbox_path, mode=dropbox.files.WriteMode.overwrite)
        else:
            # Use upload session for large files
            with open(file_path, 'rb') as f:
                upload_session_start_result = dbx.files_upload_session_start(f.read(CHUNK_SIZE))
                cursor = dropbox.files.UploadSessionCursor(
                    session_id=upload_session_start_result.session_id,
                    offset=f.tell()
                )
                commit = dropbox.files.CommitInfo(path=dropbox_path)
                
                while f.tell() < file_size:
                    if (file_size - f.tell()) <= CHUNK_SIZE:
                        dbx.files_upload_session_finish(
                            f.read(CHUNK_SIZE),
                            cursor,
                            commit
                        )
                    else:
                        dbx.files_upload_session_append_v2(
                            f.read(CHUNK_SIZE),
                            cursor
                        )
                        cursor.offset = f.tell()
        
        logger.info(f"  -> SUCCESS: Uploaded to Dropbox: {dropbox_path}")
        return True
        
    except AuthError as e:
        logger.error(f"  -> Dropbox authentication error: {e}")
        return False
    except ApiError as e:
        logger.error(f"  -> Dropbox API error: {e}")
        return False
    except Exception as e:
        logger.error(f"  -> Error uploading to Dropbox: {e}", exc_info=True)
        return False

def main():
    # Check Dropbox configuration
    if DROPBOX_ENABLED:
        if not DROPBOX_AVAILABLE:
            logger.warning("Dropbox uploads are enabled but dropbox library is not installed.")
            logger.warning("Install with: pip install dropbox")
        elif not DROPBOX_ACCESS_TOKEN:
            logger.warning("Dropbox uploads are enabled but access token is not configured.")
            logger.warning("Set DROPBOX_ACCESS_TOKEN environment variable or update the script.")
        else:
            logger.info("Dropbox uploads are ENABLED")
    
    # Create output directory
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    
    # Clear log file at startup (as requested)
    if LOG_FILE.exists():
        LOG_FILE.unlink()
    LOG_FILE.touch()
    
    # Load previously exported IDs
    exported_ids = load_exported_ids()
    
    logger.info("Connecting to Photos library...")
    try:
        photosdb = osxphotos.PhotosDB()
        logger.info("Successfully connected to Photos library")
    except (OSError, PermissionError, IOError) as e:
        error_msg = str(e)
        if "Operation not permitted" in error_msg or "Permission" in error_msg:
            logger.error(f"\n{'='*60}")
            logger.error("PERMISSION ERROR: Cannot access Photos library")
            logger.error(f"{'='*60}")
            logger.error("\nosxphotos needs Full Disk Access to read the Photos database.")
            logger.error("\nTo fix this:")
            logger.error("1. Open System Settings > Privacy & Security > Full Disk Access")
            logger.error("2. Add Terminal (or your terminal app) to the list")
            logger.error("3. Or add Python to the list")
            logger.error("4. Restart Terminal and try again")
            logger.error("\nAlternatively, you can try running Photos.app first to unlock the database.")
            logger.error(f"{'='*60}\n")
        else:
            logger.error(f"ERROR: Could not access Photos library: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"ERROR: Could not access Photos library: {e}")
        logger.error("\nThis may be a permission issue or the Photos library may be locked.")
        sys.exit(1)
    
    # Get all videos (movies=True, images=False)
    logger.info("Scanning for videos...")
    all_videos = photosdb.photos(movies=True, images=False)
    
    logger.info(f"Found {len(all_videos)} videos in library")
    
    # Filter to only videos not yet exported
    videos_to_export = []
    for video in all_videos:
        video_id = video.uuid
        if video_id not in exported_ids:
            videos_to_export.append(video)
    
    logger.info(f"Found {len(videos_to_export)} new videos to export")
    
    if not videos_to_export:
        logger.info("No new videos to export.")
        return
    
    # Export videos
    exported_count = 0
    skipped_count = 0
    
    for i, video in enumerate(videos_to_export, 1):
        logger.info("=" * 60)
        logger.info(f"Processing item {i}/{len(videos_to_export)}")
        logger.info(f"  Filename: {video.original_filename}")
        logger.info(f"  UUID: {video.uuid}")
        logger.info(f"  Date: {video.date}")
        
        # Log additional video properties
        try:
            logger.info(f"  Media type: {video.media_type if hasattr(video, 'media_type') else 'unknown'}")
            logger.info(f"  Is movie: {video.ismovie if hasattr(video, 'ismovie') else 'unknown'}")
            logger.info(f"  Has RAW: {video.has_raw if hasattr(video, 'has_raw') else 'unknown'}")
            logger.info(f"  Is missing: {video.ismissing}")
        except Exception as e:
            logger.debug(f"  Could not get all properties: {e}")
        
        # Check if video is available locally
        if video.ismissing:
            logger.warning(f"  -> SKIPPING: Video not downloaded from iCloud yet")
            skipped_count += 1
            continue
        
        # Log file path if available
        try:
            if hasattr(video, 'path') and video.path:
                logger.info(f"  Local path: {video.path}")
            if hasattr(video, 'path_original') and video.path_original:
                logger.info(f"  Original path: {video.path_original}")
        except Exception as e:
            logger.debug(f"  Could not get file paths: {e}")
        
        try:
            # Export the video
            logger.info(f"  -> Attempting export to: {OUTPUT_FOLDER}")
            # export() returns a list of exported file paths
            # edited=False (default) exports the original version
            exported_paths = video.export(
                OUTPUT_FOLDER,
                edited=False,  # Export original (not edited) version
                use_photos_export=True,  # Use Photos export (handles iCloud downloads)
                overwrite=False
            )
            
            logger.info(f"  -> Export command completed")
            logger.info(f"  -> Export returned {len(exported_paths) if exported_paths else 0} path(s)")
            
            # export() returns a list, check if it's not empty
            if exported_paths and len(exported_paths) > 0:
                exported_path = exported_paths[0] if isinstance(exported_paths, list) else exported_paths
                
                # Verify file actually exists
                if os.path.exists(exported_path):
                    file_size = os.path.getsize(exported_path)
                    logger.info(f"  -> SUCCESS: Exported to {exported_path}")
                    logger.info(f"  -> File size: {file_size:,} bytes")
                    
                    # Upload to Dropbox if enabled
                    if DROPBOX_ENABLED and DROPBOX_AVAILABLE and DROPBOX_ACCESS_TOKEN:
                        # Get just the filename for Dropbox path
                        filename = os.path.basename(exported_path)
                        dropbox_file_path = f"{DROPBOX_UPLOAD_PATH}/{filename}"
                        upload_success = upload_to_dropbox(exported_path, dropbox_file_path)
                        if not upload_success:
                            logger.warning(f"  -> WARNING: Export succeeded but Dropbox upload failed")
                    elif DROPBOX_ENABLED:
                        logger.warning(f"  -> Dropbox upload disabled or not configured")
                    
                    save_exported_id(video.uuid)
                    exported_count += 1
                else:
                    logger.warning(f"  -> WARNING: Export returned path but file doesn't exist: {exported_path}")
                    skipped_count += 1
            else:
                logger.warning(f"  -> WARNING: Export returned no paths (may not be downloaded)")
                skipped_count += 1
                
        except Exception as e:
            logger.error(f"  -> ERROR exporting: {e}", exc_info=True)
            skipped_count += 1
    
    # Summary
    logger.info("")
    logger.info("=" * 60)
    logger.info("Export Summary:")
    logger.info(f"  Total videos processed: {len(videos_to_export)}")
    logger.info(f"  Successfully exported: {exported_count}")
    logger.info(f"  Skipped (not downloaded): {skipped_count}")
    logger.info("=" * 60)

if __name__ == "__main__":
    main()
