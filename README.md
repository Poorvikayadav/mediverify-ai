# AI-Based Tablet Image Verification and Medicine Reminder (MediVerify AI)

> Student project, not a medical device. An image cannot confirm that a medicine is safe or genuine.
> The five sample tablets (Demoxin, Samplol, Testamine, Mockprofen, Trialzole) are computer drawings of **made-up** medicines.

## 1. Install the tools
1. Install **Python 3.11 or 3.12** (64-bit) from python.org. On Windows tick **Add Python to PATH**.
2. Install **VS Code** and its **Python** extension.
3. Unzip the project. In VS Code: **File > Open Folder > mediverify**.
4. Open a terminal: **Terminal > New Terminal**.

## 2. Install the libraries
Windows (PowerShell):

    python -m venv venv
    venv\Scripts\activate
    python -m pip install --upgrade pip
    pip install -r requirements.txt

macOS / Linux: use `python3 -m venv venv` and `source venv/bin/activate`, then the same two pip commands.

If PowerShell refuses to activate: `Set-ExecutionPolicy -Scope Process RemoteSigned`, then activate again.
The download is large (TensorFlow, and EasyOCR with PyTorch). Allow some time.
In VS Code press Ctrl+Shift+P, choose **Python: Select Interpreter**, and pick the `venv` one.

## 3. Run
    python app.py

Open http://127.0.0.1:5000 in **Chrome or Edge**. Stop with Ctrl+C.
A trained demo model is included, so you can scan straight away using `sample_images/`.
The **first scan** needs internet: EasyOCR downloads its reading models once.

## 4. Five-minute demo
1. Register and log in.
2. Press **Turn on alarm and voice** (browsers block sound until you click).
3. Reminders: add `Demoxin`, strength `5 mg`, today's date, a time 2 minutes from now.
4. Keep the page open. The alarm appears within about 30 seconds of that time.
5. Press **Scan the tablet** and upload `sample_images/Samplol_20.jpg`: red mismatch warning.
6. Upload `sample_images/Demoxin_5.jpg`: match. Press **I have taken it**.
7. Open **History**.

## 5. Folder structure
    mediverify/
    ├── app.py            starts the site, CSRF protection
    ├── config.py         settings and thresholds
    ├── database.py       SQLite tables
    ├── auth.py           register, login, logout, profile
    ├── routes.py         pages and APIs
    ├── verification.py   match / mismatch rules
    ├── scheduler.py      APScheduler reminder job
    ├── notifier.py       desktop pop-up, sound, voice
    ├── ai/
    │   ├── preprocess.py OpenCV crop and resize
    │   ├── ocr.py        EasyOCR imprint reading
    │   └── predictor.py  model and reliability checks
    ├── ml/
    │   ├── generate_dataset.py  makes the sample dataset
    │   └── train.py             trains the CNN
    ├── templates/        base layout and 9 pages
    ├── static/           css, js, sounds, vendor (Bootstrap)
    ├── models/           tablet_model.keras, model_info.json
    ├── sample_images/    photos to try
    ├── tests/test_app.py
    ├── dataset/  uploads/  instance/   filled when you run things
    └── requirements.txt

Every file is already in its correct place; you do not need to copy any code.

## 6. How the parts connect
    Browser (templates + static/js)
       | photo sent with fetch()            | asks /api/due every 10 s
       v                                    v
    Flask routes.py ----------------> SQLite (database.py)
       |                                    ^
       v                                    | writes due reminders every 15 s
    ai/predictor.py                    scheduler.py --> notifier.py
       preprocess -> CNN -> OCR
       |
    verification.py -> match / mismatch / unreliable

Tables: `users`, `medicines`, `medicine_schedules`, `scan_history`, `reminder_history`.

## 7. Study it module by module
1. **Database**: `database.py`. Tables link by ids (`user_id`, `medicine_id`).
2. **Accounts**: `auth.py`. Passwords are stored as Werkzeug hashes, never as text.
3. **Pages**: `routes.py` and `templates/`. `base.html` holds the menu; other pages extend it.
4. **Dataset and training**: `ml/`.
5. **Prediction**: `ai/` and `verification.py`.
6. **Reminders**: `scheduler.py`, `static/js/app.js`.
7. **Tests**: `python -m unittest discover tests -v` (expected: 8 tests, OK).

## 8. Train the model
    python ml/generate_dataset.py     # 150 images for each of 5 sample tablets
    python ml/train.py                # transfer learning (MobileNetV2), downloads weights once
    python ml/train.py --scratch      # small CNN, no download

The included model was made with `--scratch`. Restart `app.py` after training.

How it works: OpenCV cuts out the tablet and resizes it to 160x160. Images are split about 70% training,
15% validation, 15% testing. Random flips, rotations, zoom and contrast add variety.
A CNN learns shape and colour; transfer learning reuses a network already trained on many photos.

### Using your own tablet photos
1. Delete the demo folders in `dataset/` (if present).
2. Make one folder per tablet, named `Name Strength`, for example `dataset/Cetirizine 10/`.
3. Add at least 100 photos each: both sides, different light, backgrounds and angles. One tablet per photo.
4. Create `dataset/imprints.json`: `{"Cetirizine 10": "CODE"}` with the letters printed on each tablet.
   Use `""` if it has none. Such tablets are much easier to confuse with look-alikes.
5. Run `python ml/train.py`. Do not run `generate_dataset.py` again, as it rewrites `imprints.json`.

## 9. When the app says "Cannot identify"
A classifier always picks one of its classes, even for a tablet it has never seen.
So a result is accepted only if all of these pass: photo quality, confidence of 80% or more,
a clear lead over the second guess, similarity to the training photos, and the printed code being read.

In testing, confidence and similarity checks alone **wrongly accepted many unfamiliar drawn tablets**.
Requiring the printed code (`REQUIRE_IMPRINT = True`) stopped all of them in that test. Keep it on.
The cost is that you sometimes need to retake a photo with the printed side up.

## 10. Test results and limits (say these in your viva)
- 100% accuracy on 115 held-out drawn images. Drawn images are very easy. **This says nothing about real tablets.**
- 100 more fresh drawings of known tablets: all identified. 100 drawings of 5 unfamiliar designs: none accepted.
- With real photos expect lower accuracy. Test with tablets and photos that were not used for training.
- The MobileNetV2 route has not been trained with its downloaded weights.
- Desktop pop-up, speaker sound, voice, microphone and camera could not be tried where this was built. Test them on your PC.

## 11. Manual test checklist
| Test | Expected output |
|---|---|
| Register with a short password | "Password must be at least 8 characters." |
| Upload matching sample | Green "Appearance matches" |
| Upload a different sample | Red "Does NOT match" |
| Upload a selfie or a blank wall | Yellow "Cannot identify" |
| Upload a text file renamed .jpg | "not a readable image" |
| Reminder time arrives | Alarm box, beep, spoken message, repeats about every 30 s |
| Close and reopen the page | Alarm returns until the dose is scanned or skipped |

## 12. How reminders behave
- A dose can be marked taken only after a scan. If the scan does not match, the user must confirm
  they checked the label. History records which of the two happened.
- **Skip** and **snooze** exist so nobody is pushed to take a doubtful tablet to stop an alarm.
- `app.py` and a browser tab must stay open and the computer awake. This is not a phone alarm.
- Desktop alerts appear on the computer running Flask. Doses more than 24 hours old are not created.

## 13. Fixing errors
| Problem | Fix |
|---|---|
| `python` not recognised | Reinstall Python with "Add to PATH", or use `py` |
| `No module named ...` | Activate `venv`, then `pip install -r requirements.txt` |
| TensorFlow will not install | Use Python 3.11 or 3.12, 64-bit |
| No sound or voice | Click "Turn on alarm and voice"; check volume |
| No desktop pop-up | Allow notifications for Python and the browser; see the terminal warning |
| Camera blocked | Allow it in the address bar; use `127.0.0.1` |
| Always "could not read the expected letters" | First scan needs internet; look for "OCR switched off" in the terminal; use a sharper photo |
| Port 5000 busy | Change `port=5000` in `app.py` |

Note: `playsound3` is used because the original Playsound package often fails on new Python versions.

For another error, copy the **whole** terminal message and ask for help with it.
