# iCloud Photos to Dropbox Export

This solution automatically exports videos from the macOS Photos app to a local Dropbox folder, designed to work around limited local storage.

## How It Works

1.  **AppleScript (`export_videos.applescript`):** This script communicates with the Photos app to find and export any new videos that haven't been exported before.
2.  **Scheduler (`com.user.exporticloudvideos.plist`):** This is a `launchd` configuration file that runs the AppleScript automatically every day at 2:00 AM.
3.  **Logging:** The script keeps a log (`exported_videos.log`) in the output directory to track which videos have been exported, preventing duplicates. It also creates output (`.out.log`) and error (`.error.log`) logs for monitoring.

## Prerequisites

Before you begin, ensure you have done the following:

1.  Open the **Photos** app on your Mac.
2.  Go to **Photos > Settings > iCloud**.
3.  Ensure **iCloud Photos** is enabled.
4.  Select **"Download Originals to this Mac"**. This is critical for the script to access the full-quality videos.

## Files

*   `export_videos.applescript`
    *   The main script that performs the export.
    *   **You can edit this file to change the output directory.**
*   `com.user.exporticloudvideos.plist`
    *   The `launchd` configuration file that schedules the script.
*   `README.md`
    *   This file.

## Configuration

To change the export destination, edit the `export_videos.applescript` file and modify this line:

```applescript
set outputFolder to "/Users/tim/Dropbox/iCloud-Photos/exported"
```

## Managing the Scheduled Job

The scheduled job is managed by `launchd` using the `launchctl` command.

*   **To stop the daily job:**

    ```bash
    launchctl unload ~/Library/LaunchAgents/com.user.exporticloudvideos.plist
    ```

*   **To restart the daily job:**

    ```bash
    launchctl load ~/Library/LaunchAgents/com.user.exporticloudvideos.plist
    ```

## Monitoring

You can check the script's activity by viewing the log files located in your output directory (`/Users/tim/Dropbox/iCloud-Photos/exported`):

*   `export_videos.out.log`: Shows standard output and success messages.
*   `export_videos.error.log`: Records any errors that occur.

## Manual Execution

To run the export process manually at any time, open the Terminal app and run the following command:

```bash
osascript /Users/tim/tmp/icloud/export_videos.applescript
```
