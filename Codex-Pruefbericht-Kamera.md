# Review report on the camera integration of the turntable app

> Note on paths: at the time of this review the app folder was called `DrehtellerApp`. It has since been renamed to `Scan-Ninja-3D`, and the file references below use the current folder name. Line numbers refer to the code as it was at the time of the review.

Before an unattended capture series, the overwriting of existing images, the success check after a shot and closing during a transfer should be fixed. In the test with mock objects the app was able to overwrite existing images, count a shot without an image as a success, and leave a camera call hanging after the USB thread had ended.

The review covered the current Python source code of the app, the USB and Wi-Fi paths, and the Nano firmware replies relevant to the capture series. The reproductions ran with Python 3.12.10, simulated camera and Nano replies, and temporary files under `DrehtellerApp/.work` (now `Scan-Ninja-3D/.work`). The real motor and the camera were not touched. Only this report was added.

## High severity

### 1. Retrying and saving can destroy existing images

- **Locations** `Scan-Ninja-3D/sony_usb.py:329–341`, `Scan-Ninja-3D/drehteller.py:436–443`, `:474–488`, `:542–551`.
- **Reproduced.** After `foto-002.jpg` has been saved, `NEXT` is rejected. On the next **Start**, the app again takes the unchanged Nano index as the photo counter and chooses `foto-002` once more. `_fetch` replaces an existing `foto-002.jpg` without asking. In a second reproduction the simulated disk allowed two bytes to be written and then reported "disk full". The older JPEG file had then been replaced by the two-byte fragment. If the RAW part of a RAW+JPG shot fails, the retry can likewise replace files that have already been saved.
- **Fix.** Record per grid position whether the image has already been saved. After a failed `NEXT`, repeat only the movement. Write new image data to a temporary file in the target folder and publish it under a collision-free name only after the transfer is complete. Check the target folder and its writability before triggering the shot.

### 2. Partial USB transfers and empty image objects count as saved

- **Locations** `Scan-Ninja-3D/sony_usb.py:250–277`, `:329–342`.
- **Reproduced.** The simulated WPD driver announces nine bytes, delivers three and confirms the end of the transfer. `_read` returns the three bytes without a length check. An empty object info together with empty image data produced an empty `.jpg` with a success message. A truncated RAW file name produced a wrong extension. If an error occurs in `READ_DATA`, the transfer context that has already been opened is not ended. The write path also does not evaluate the number of bytes written as reported by the driver. [Microsoft on WPD read sizes](https://learn.microsoft.com/en-us/windows/win32/wpd_sdk/wpd-command-mtp-ext-read-data), [Microsoft on the end of a transfer](https://learn.microsoft.com/en-us/windows/win32/wpd_sdk/wpd-command-mtp-ext-end-data-transfer), [Microsoft on WPD write sizes](https://learn.microsoft.com/en-us/windows/win32/wpd_sdk/wpd-command-mtp-ext-write-data)
- **Fix.** Compare the reported transfer size with the bytes actually read or written. Continue receiving in blocks where necessary. Close a context that has been started even in the event of an error. Check object info, file type and image content before saving.

### 3. A faulty camera reply can advance a grid position without a photo

- **Locations** `Scan-Ninja-3D/sony_usb.py:44–77`, `:326–327`, `:357–364`, `Scan-Ninja-3D/sony.py:105–123`, `:165–173`, `Scan-Ninja-3D/drehteller.py:480–490`.
- **Reproduced.** An unknown PTP type or a PTP string that is too short ahead of `D215` hides the entry for the pending image. For `_pending` the result is the same as a valid status without an image. If `_pending` returns "image present" while waiting and "no image" on the next query, `_take_picture` successfully returns an empty list. In the Wi-Fi path, the HTTP JSON reply `{"id":1}` without `result` and without an error was sufficient. The app counts both an empty USB result and the apparent Wi-Fi confirmation as a photo and sends `NEXT` in the grid run.
- **Fix.** Treat incomplete property replies as a camera error. In the USB path, confirm at least one validly saved file and, for the selected dual format, both image types. In the Wi-Fi path, require a valid capture result. Only then count the photo and move on.

### 4. Camera calls can hang without any feedback

- **Locations** `Scan-Ninja-3D/sony_usb.py:121–154`, `:218–226`, `:344–364`, `Scan-Ninja-3D/drehteller.py:334–346`, `:348–350`.
- **Reproduced.** While a USB job is running, `close()` enqueues the end signal. A second caller still sees a live thread and enqueues its job behind the end signal. The USB thread ends, and the second caller stays stuck in `answer.get()`. The preliminary loop for old camera objects was also reproduced. With `D215` permanently set, fetching continued even with `timeout=0`, and the shutter release was never reached.
- **Inferred from the code.** A blocking WPD `SendCommand` can also leave the app without feedback. The capture timeout is only set after the shutter is released and cannot interrupt a single driver call. If the camera event fails to arrive, `camera_busy` remains set and **Disconnect camera** remains disabled.
- **Fix.** Refuse new jobs once closing has begun and deliver an error to waiting callers. Wait for a job result only for a limited time and handle its expiry in the user interface. Provide time or count limits for fetching old and new camera objects. After a driver call that cannot be terminated, lock the affected session and show the connection error.

### 5. The window can close during a shot or a save operation

- **Locations** `Scan-Ninja-3D/drehteller.py:301–317`, `:334–346`, `:493–494`, `Scan-Ninja-3D/sony_usb.py:81–85`.
- **Reproduced.** With `camera_busy=True`, closing the window proceeds all the way to `destroy()` without closing the camera or waiting for the result of the job. Through the same action, with the Nano connected, the app only waits for the serial disconnect to complete. Both camera threads are started as daemons.
- **Inferred from the code.** If the process is terminated while an image file is being written, a fragment can be left behind. Whether the Sony still holds another copy at that moment was not checked on the device.
- **Fix.** When the window is closed, stop the series and handle the running camera job until a defined completion or a displayed time limit. Release the camera in its own thread. Protect file saving against interruption with the fix from finding 1.

## Medium severity

### 6. Starting at a later grid position counts photos that were never taken

- **Locations** `Scan-Ninja-3D/drehteller.py:530–553`, `:436–438`, `:641–650`.
- **Reproduced.** After manual single steps, a platter that has not yet been photographed is at index 3. **Start** with automatic triggering creates a new series folder, already counts three photos before the first shot, and uses `foto-004` for the first image. The final message therefore includes images that were never saved for this series. In addition, selecting a folder during an interruption resets `scan_folder`, while the position index is retained.
- **Fix.** Keep a resume state only for a series that was actually started, and for its target folder. Count the number of saved photos separately from the Nano index. Begin a new complete scan after `ZERO`, or count a deliberately started partial run as such.

### 7. Manual shot and platter movement can begin at the same time

- **Locations** `Scan-Ninja-3D/drehteller.py:426–429`, `:530–569`, `:579–600`.
- **Reproduced.** A `JOG` was sent from the app while `camera_busy` was set for a manual photo in progress. Conversely, with `operation="run"` and `state="MOVING"`, **Shoot** triggered the camera action. With a longer exposure the platter can therefore move during the shot. The automatic series is not affected by this in the reproduced normal sequence.
- **Fix.** Block a new manual shot while the platter is active or settling. Reject movement commands while a shot is in progress. **Stop** should remain reachable.

### 8. A failed format selection leaves an open USB session behind

- **Location** `Scan-Ninja-3D/drehteller.py:348–382`.
- **Reproduced.** `UsbCamera.find()` returns an opened camera and the first call to `set_format()` fails. The app then searches via Wi-Fi. Even if the Wi-Fi search fails, it does not call `close()` for the opened USB camera. The USB thread can keep waiting and occupy the session for the next connection attempt.
- **Fix.** On initialisation errors, close the already opened USB session before switching to Wi-Fi, or keep the USB connection and report the format-setting error separately.

### 9. Valid JSON with wrong field types prevents start-up

- **Locations** `Scan-Ninja-3D/drehteller.py:122–140`, `:384–398`.
- **Reproduced.** With `{"ordner":42}`, `Path()` raises a `TypeError`. With `{"format":[]}`, the check against `FORMATS` likewise fails with a `TypeError`. The app ends initialisation before the window is built. Syntactically broken JSON, by contrast, falls back to the default settings.
- **Fix.** Validate `ordner` and `format` individually on loading and use the defaults for invalid values. Write settings to a temporary file first and then replace, so that an interrupted write does not damage the existing data.

### 10. ISO auto cannot be left from the user interface, and fractional shutter speeds are displayed incorrectly

- **Locations** `Scan-Ninja-3D/sony_usb.py:29–34`, `:303–324`, `Scan-Ninja-3D/drehteller.py:39–68`, `:459–467`.
- **Reproduced.** With a current ISO value of `AUTO`, the selection `400` is accepted, but `_set_exposure` exits before the first camera command. The message refers generally to mode M, even if M is already set. The test value `5/13 s` (about 0.385 s) is displayed as `1/2` because of integer division, while the comparison function calculates with the correct ratio. Whether exactly this fraction occurs on the actual device was not checked.
- **Fix.** With ISO `AUTO`, show a hint to switch on the camera until a working command for the change has been confirmed. Display shutter speeds as a correctly reduced fraction or as a decimal value.

## Checks without further findings

- The simulated three-position scan from `READY 0` triggered three times, sent `NEXT` three times and reported three photos after `DONE`. A camera error before the confirmed shot halted the scan. **Start** retried the same position.
- After **Stop**, `BOOT` and a disconnected Nano, a late result from the interrupted scan did not trigger another `NEXT` command.
- A simulated USB device error reported back immediately was translated into a `CameraError`. The USB thread accepted further jobs afterwards. In the simulated scan the app reported the error and halted the series.
- A missing target folder was created on the first save. An ordinary write error was reported. The consequences for image data already transferred at that point are described in findings 1 and 2.
- The Wi-Fi path switched from `actTakePicture` to `awaitTakePicture` on `40403`. The code ends the exposure adjustment on a stably unchanged value, a skipped target, or after 80 iterations at the latest, provided the driver calls return.

## Still to be checked on the actual setup

- Unplug the real device during triggering, fetching and adjusting. Check the time until the error message, the release of the WPD context, and re-login.
- Check actual WPD replies on partial transfers, Sony property data for ISO `AUTO` and `BULB`, long exposures, and the gap between the JPEG and the RAW object. Determine when the camera removes a transferred object from its buffer and whether it is additionally stored on the memory card.
- Check a short automatic grid run with the real Sony, the Nano and the mounted platter, as well as closing during a real file transfer.
- Check Wi-Fi discovery and capture confirmation on the actual RX100 IV, as well as the permission check with a target medium that is really write-protected or full. The error paths of file saving were checked here using mock objects.
