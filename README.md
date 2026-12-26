# Typeless Access

An NVDA add-on that makes the Typeless voice dictation app on Windows easier to use for blind NVDA users.

Updated for Typeless 2.17. Spoken messages are in Arabic.

## Features
- Announces when dictation starts and stops, with a short tone. It follows the quick tap of the right Alt key, the Typeless dictation key.
- Announces Typeless translation (right Alt+Shift) and Ask anything (right Alt+Space). Tap right Alt to end either.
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
- NVDA+Alt+K: turn the add-on's extra key watcher on or off (rarely needed, see below)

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
The add-on only watches for the quick tap of the right Alt key and the right Alt+Shift (translation) and right Alt+Space (Ask anything) combinations. It does not record, store or send what you type. When Typeless starts after NVDA, Typeless can take the right Alt key before NVDA sees it: only then does the add-on use a small keyboard hook of its own. NVDA+Alt+K turns it on if the announcements stop, or off if Typeless misses a shortcut.

## What's new in 1.0.12
- Updated for Typeless 2.17, where Settings opens as a dialog over the main pages.
- Alt+1, Alt+2, Alt+3 and Alt+6 now close the Settings dialog by themselves and carry on. Alt+8, Alt+9 and NVDA+Alt+9 do the same when the dialog hides what they need.
- Alt+4, Alt+5 and Alt+7 open the matching tab when the Settings dialog is already open.
- The shortcuts to the main pages stop at the button they need instead of reading the whole window first, so they answer faster.
- Ask anything (right Alt+Space) is now announced when it starts and when it ends. Before, ending it was announced as a new dictation.
- Alt+8, Alt+9 and NVDA+Alt+9 answer faster: they no longer read the whole page.
- Start and stop are no longer swapped when the Typeless overlay was already open, or opened very quickly. The dictated text is now kept for NVDA+Alt+C in that case too.
- An announcement that NVDA cut off is said again once, not twice in a row.
- The add-on no longer stands between the keyboard and Typeless unless it has to, and leaves the Typeless overlay alone once the text has arrived.
- Translation is announced as translation when Shift is pressed before right Alt too, not only after it.
- If Typeless takes plain dictation when you asked for translation or Ask anything, the add-on tells you (English Typeless interface).
- Alt+7 no longer says that Help was not found while the browser is opening it.
- When Typeless does not react to a tap, the add-on now says so instead of announcing a start or stop that did not happen.
- After a dictation or translation, tapping right Alt again before the text arrives is no longer announced as a new dictation.
- The unlabeled buttons of the dialog now have names: Close, and Delete with the shortcut it deletes.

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
That key belongs to Typeless. In Typeless Settings, under Shortcuts, activate the shortcut beside Dictate and press the key you want, for example Right Alt.

## الشرح بالعربية
إضافة لقارئ الشاشة NVDA تجعل تطبيق الإملاء الصوتي Typeless أكثر توافقاً مع المكفوفين. تنطق بدء الإملاء وتوقفه، وتحفظ آخر نص، وتسمّي الأزرار بلا أسماء، وتقرأ الإحصاءات والسلاسل، وفيها اختصارات للتنقل. التفاصيل الكاملة بالعربية في ملف المساعدة داخل الإضافة: doc/ar/readme.html

## Contact
Mohammed Alfehaida, malfehaida@gmail.com

## License
GNU General Public License, version 2 or later (GPL-2.0-or-later). See the LICENSE file.
