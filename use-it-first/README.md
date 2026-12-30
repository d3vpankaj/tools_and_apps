# Use It First

Shows which food in your kitchen to eat first, so less of it ends up in the bin.

<img src="screenshot.png" alt="Use It First listing food by how soon it runs out" width="360">

## The problem

Food gets pushed to the back of the fridge and forgotten until it is past its date. Use It
First keeps a short list of what you have, with whatever runs out soonest at the top, so
you can open it before cooking and see what needs using.

## Features

- Sorts food into Past its date, Today, Next 3 days and Later
- Quick buttons for common dates, or pick one from a calendar
- Filter by fridge, cupboard or freezer
- Mark food as eaten or thrown away, with undo
- Counts what you ate and what you threw away this month
- Follows your device's light or dark setting
- Saved on your device. There is no account and nothing is uploaded

## Tech

Flutter, with `shared_preferences` to save the list.

## Install and run

You need [Flutter](https://docs.flutter.dev/get-started/install) 3.44 or newer.

```
git clone -b use-it-first https://github.com/d3vpankaj/tools_and_apps
cd tools_and_apps/use-it-first
flutter pub get
flutter run -d chrome
```

To put it on an Android phone, connect the phone and use `flutter run`, or build an APK
with `flutter build apk`. Run the tests with `flutter test`.

## Example

1. Tap **Add food**, type "Spinach", choose **Fridge** and **Tomorrow**, then **Save**.
2. It appears under **Next 3 days**.
3. Tap the tick when you eat it, or the bin if you throw it away.

To look around first, tap **Try it with sample food** on the empty screen.

## Limitations

- You type in the dates yourself. It does not scan barcodes or know how long food lasts.
- It does not send reminders, so you need to open it.
- The list stays on one device or browser. Clearing the browser's data deletes it.
- The Android version has been built but not tried on a phone. iOS is not set up.
