# Typeless Access

An NVDA add-on that makes the Typeless voice dictation app on Windows easier to use for blind NVDA users.

Tested with Typeless 2.13. Spoken messages are in Arabic.

## Features
- Announces when dictation starts and stops, with a short tone. It follows the quick tap of the right Alt key, the Typeless dictation key.
- Reads the dictated text back when Typeless has written it.
- Reads the floating status bar shown while dictating.
- Saves the last dictated text or answer, and can read it back or copy it.
- Names the unlabeled sidebar buttons (Account, Contact us, Settings, Help) in focus and browse mode.
- Reads stats, streaks and the Check for updates text when you press Tab.
- Offers a list of all controls with clear names.

## Shortcuts, from any program
- NVDA+Alt+T: read the floating status bar
- NVDA+Alt+L: read the last saved text
- NVDA+Alt+C: copy the last saved text
- NVDA+Alt+R: toggle automatic reading of the dictated text
- NVDA+Alt+A: toggle the start and stop announcements (the text is still read)
- NVDA+Alt+9: read your stats and streaks without opening the app
- NVDA+Alt+K: install the add-on's key watcher again (a rarely needed repair, see below)

## Shortcuts, inside the Typeless window
- NVDA+Alt+E: list of all controls
- NVDA+Alt+S: toggle reading of skipped text
- Alt+1 to Alt+7: Home, History, Dictionary, Settings, Account, Contact us, Help
- Alt+8: Check for updates
- Alt+9: read stats and streaks

All shortcuts can be changed in NVDA menu, Preferences, Input gestures, Typeless category.

## Install
Download the .nvda-addon file from the Releases page, open it, confirm, and restart NVDA.

## The dictation key
The add-on knows that dictation started or stopped from a quick tap of the right Alt key, so keep right Alt as the Typeless dictation key. Left Alt is ignored. Holding the key down, or pressing it together with another key, is not counted as a tap.

## Privacy and the key watcher
The add-on only watches for the quick tap of the right Alt key and the Alt+Shift combination used for translation. It does not record, store or send what you type. It keeps a small keyboard hook of its own, installed a few seconds after Typeless starts, because Typeless can otherwise take the right Alt key before NVDA sees it when Typeless starts after NVDA. If the dictation announcements ever stop, press NVDA+Alt+K to install the watcher again.

## What's new in 1.0.1
- Copying something while you dictate no longer confuses the start and stop announcements, and it is not read as the dictated text. The clipboard is now watched for 30 seconds after dictation stops instead of 90.
- After a translation that ended on its own, the next normal dictation is no longer announced as a translation.
- NVDA no longer freezes at the start of every dictation in a very large document: a field that was slow to read is not read again while it has the focus.
- The Help button in the Add-on Store now opens the add-on's help.
- Small icons on other pages are no longer named as the activity chart arrows, and a row of four icons outside the sidebar is no longer named Account, Contact us, Settings and Help.
- The key watcher is installed only while Typeless runs, and it is installed again by itself if Windows removes it. Lighter on the computer while Typeless is closed.

## What's new in 1.0.0
- Works right after the computer starts, without restarting NVDA. Typeless is now found from the process list, so the add-on no longer waits for a Typeless window to exist.
- Fixes the case where Typeless, starting after NVDA, took the right Alt key so the add-on never heard the tap.
- Keeps start and stop announcements in step, even after NVDA freezes for a moment and a key release is lost.
- Typeless restarts and updates are noticed, and the add-on carries on without restarting NVDA.
- Lighter on NVDA: the search for the Typeless Status window now backs off while the window does not exist.
- Tested with Typeless 2.13.

## Changing the Typeless dictation key
That key belongs to Typeless. In Typeless Settings, under Keyboard shortcuts, activate the shortcut beside Dictate and press the key you want, for example Right Alt.

## الشرح بالعربية
إضافة لقارئ الشاشة NVDA تجعل تطبيق الإملاء الصوتي Typeless أكثر توافقاً مع المكفوفين. تنطق بدء الإملاء وتوقفه، وتحفظ آخر نص، وتسمّي الأزرار بلا أسماء، وتقرأ الإحصاءات والسلاسل، وفيها اختصارات للتنقل. التفاصيل الكاملة بالعربية في ملف المساعدة داخل الإضافة: doc/ar/readme.html

## Contact
Mohammed Alfehaida, malfehaida@gmail.com

## License
GNU General Public License, version 2 or later (GPL-2.0-or-later). See the LICENSE file.
