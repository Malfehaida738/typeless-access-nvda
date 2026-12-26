# Typeless Access - NVDA add-on
# Copyright (C) 2026 Mohammed Alfehaida
# This file is covered by the GNU General Public License, version 2 or later.
# See the file LICENSE for more details.

# Typeless Access - global part.
# Spots the quick right-Alt tap that starts and stops a Typeless dictation, announces it,
# reads the dictated text back (clipboard, with the focused field as a fallback),
# reads the floating "Status" window, and keeps the last transcript / answer.

import time
import threading
import ctypes
import wx
from ctypes import wintypes

import globalPluginHandler
import appModuleHandler
import api
import ui
import tones
import core
import controlTypes
import textInfos
from scriptHandler import script
from logHandler import log

try:
	from NVDAObjects.IAccessible import getNVDAObjectFromEvent
except Exception:
	getNVDAObjectFromEvent = None

# Our announcements use the highest speech priority, so other speech does not push them out.
try:
	from speech.priorities import Spri
except Exception:
	Spri = None
# Called whenever NVDA cuts speech off: the log shows when it ate one of our announcements.
try:
	from speech.extensions import pre_speechCanceled
except Exception:
	pre_speechCanceled = None

CATEGORY = "Typeless"
ADDON_VERSION = "1.0.12"
POLL_MS = 300
OBJID_CLIENT = -4
AFTER_STOP_SECONDS = 30
RIPE_POLLS = 3
VK_RMENU = 0xA5  # the right Alt key
SHIFT_KEYS = (0x10, 0xA0, 0xA1)
VK_SPACE = 0x20
TRANSLATE_HOLD_MAX_SECONDS = 6.0
# Text this soon after a "start" said over an already open overlay is the result of a dictation that
# this tap ended: read it, keep it for NVDA+Alt+C, and put start and stop back in step.
SWAPPED_TEXT_SECONDS = 6.0
TRANSLATE_CONFIRM_MS = 700
TAP_MAX_SECONDS = 1.0
# Typeless found later than this after the add-on loaded has started after NVDA.
OWN_HOOK_AFTER_SECONDS = 3.0
TAP_DEBOUNCE_SECONDS = 0.35
# After this long without a second tap, ask the Typeless overlay whether it is still recording.
RECORDING_CHECK_SECONDS = 180
RECORDING_MAX_SECONDS = 1800
# How long the clipboard is watched for the dictated text after dictation stops.
# Kept short: anything the user copies in this window would be taken for the dictated text.
CAPTURE_SECONDS = 30
# The focused field is compared again after these delays (ms) when the clipboard showed nothing.
FALLBACK_DELAYS = (1800, 2500, 4000, 6000)
# Reading the whole field is skipped when it proved slow (very large documents).
SLOW_FIELD_SECONDS = 0.25
PID_TTL_SECONDS = 30
# A "this process is not Typeless" answer is remembered only briefly: right after the PC starts,
# a process can be asked about before it is ready, and a long-lived "no" kept the add-on deaf.
PID_MISS_TTL_SECONDS = 3
# How long the add-on waits before it looks again for a Status window it could not find.
STATUS_LOOKUP_BACKOFF_SECONDS = 1.5
# No right-Alt press event for this long means a release was lost: forget the stale press.
ALT_STALE_SECONDS = 2.0
# If NVDA cuts speech off this soon after one of our announcements, we say it once more.
SPEECH_CUT_SECONDS = 0.6
# A tap can be lost while NVDA freezes, which turns every start into a stop and back.
# Dictated text that arrives this soon after our own "stop" is the late text of that dictation.
LATE_TEXT_SECONDS = 4.0
# If the Typeless overlay is open this long after our last "stop" while we think dictation is off,
# the next tap is read as a stop (we lost the start tap).
OVERLAY_RESYNC_SECONDS = 60.0
# A translation or an answer takes longer to arrive than a dictation, with the Typeless overlay still
# open. Another right-Alt tap in that time is the same stop again: it does not start a dictation.
RESULT_WAIT_SECONDS = 8.0
# What a recording is for: plain dictation, translation (right Alt + Shift), or a spoken request to
# Typeless (Ask anything, right Alt + Space). All three are ended with a tap of right Alt.
DICTATE, TRANSLATE, ASK = "dictate", "translate", "ask"
START_TEXTS = {DICTATE: "بدأ الإملاء", TRANSLATE: "بدأت الترجمة", ASK: "اسأل Typeless"}
STOP_TEXTS = {DICTATE: "توقف", TRANSLATE: "توقفت الترجمة", ASK: "انتهى السؤال"}
MODE_TEXTS = {TRANSLATE: "Translating", ASK: "Ask anything"}
INSTEAD_TEXTS = {TRANSLATE: "بدأ الإملاء بدل الترجمة", ASK: "بدأ الإملاء بدل السؤال"}
FAILED_TEXTS = {DICTATE: "لم يبدأ الإملاء", TRANSLATE: "لم تبدأ الترجمة", ASK: "لم يبدأ السؤال"}

# Words Typeless shows that we translate instead of reading as is.
KNOWN = {
	"Thinking": "يعالج",
	"Ask anything": None,
	"Copy": None,
	"\"": None,
	"Copy last transcript": None,
}

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
_user32.EnumWindows.restype = wintypes.BOOL
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetWindowTextW.restype = ctypes.c_int
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.IsWindow.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetWindowRect.restype = wintypes.BOOL
_user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowExW.restype = wintypes.HWND
_user32.GetClipboardSequenceNumber.argtypes = []
_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short
_user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
_user32.OpenClipboard.argtypes = [wintypes.HWND]
_user32.OpenClipboard.restype = wintypes.BOOL
_user32.CloseClipboard.argtypes = []
_user32.CloseClipboard.restype = wintypes.BOOL
_user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
_user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
_user32.GetClipboardData.argtypes = [wintypes.UINT]
_user32.GetClipboardData.restype = wintypes.HANDLE
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalLock.restype = wintypes.LPVOID
_kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalUnlock.restype = wintypes.BOOL
CF_UNICODETEXT = 13

# Our own low-level keyboard hook. Windows calls the hook installed last first, so a hook installed
# after Typeless has started sees the right-Alt key before Typeless can take it away from NVDA.
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_QUIT = 0x0012
WM_REHOOK = 0x8001  # WM_APP + 1: asks the hook thread to install the hook again
WM_UNHOOK = 0x8002  # WM_APP + 2: asks the hook thread to remove the hook (Typeless closed)
# If the key state watcher sees a tap that no hook reported, Windows may have removed our hook
# (it does so silently when a hook answers too slowly): install it again, at most this often.
AUTO_REHOOK_SECONDS = 10.0
LLKHF_EXTENDED = 0x01
LLKHF_INJECTED = 0x10
_LRESULT = ctypes.c_ssize_t
_HOOKPROC = ctypes.WINFUNCTYPE(_LRESULT, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)


class _KBDLLHOOKSTRUCT(ctypes.Structure):
	_fields_ = [
		("vkCode", wintypes.DWORD),
		("scanCode", wintypes.DWORD),
		("flags", wintypes.DWORD),
		("time", wintypes.DWORD),
		("dwExtraInfo", ctypes.c_size_t),
	]


_user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
_user32.SetWindowsHookExW.restype = ctypes.c_void_p
_user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
_user32.UnhookWindowsHookEx.restype = wintypes.BOOL
_user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]
_user32.CallNextHookEx.restype = _LRESULT
_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetMessageW.restype = ctypes.c_int
_user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
_user32.PeekMessageW.restype = wintypes.BOOL
_user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
_user32.PostThreadMessageW.restype = wintypes.BOOL
_kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
_kernel32.GetModuleHandleW.restype = ctypes.c_void_p
_kernel32.GetCurrentThreadId.argtypes = []
_kernel32.GetCurrentThreadId.restype = wintypes.DWORD

# Process list (Toolhelp): tells whether Typeless runs without needing any of its windows to exist yet.
TH32CS_SNAPPROCESS = 0x2


class _PROCESSENTRY32W(ctypes.Structure):
	_fields_ = [
		("dwSize", wintypes.DWORD),
		("cntUsage", wintypes.DWORD),
		("th32ProcessID", wintypes.DWORD),
		("th32DefaultHeapID", ctypes.c_size_t),
		("th32ModuleID", wintypes.DWORD),
		("cntThreads", wintypes.DWORD),
		("th32ParentProcessID", wintypes.DWORD),
		("pcPriClassBase", wintypes.LONG),
		("dwFlags", wintypes.DWORD),
		("szExeFile", ctypes.c_wchar * 260),
	]


_kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
_kernel32.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
_kernel32.Process32FirstW.restype = wintypes.BOOL
_kernel32.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PROCESSENTRY32W)]
_kernel32.Process32NextW.restype = wintypes.BOOL
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
_kernel32.CloseHandle.restype = wintypes.BOOL
_INVALID_HANDLE = ctypes.c_void_p(-1).value


def _typelessPids():
	"""The process ids of every running Typeless process, read from the process list.
	An empty set means Typeless is not running; None means the list could not be read."""
	snap = _kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
	if not snap or snap == _INVALID_HANDLE:
		return None
	pids = set()
	try:
		entry = _PROCESSENTRY32W()
		entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
		ok = _kernel32.Process32FirstW(snap, ctypes.byref(entry))
		while ok:
			if entry.szExeFile.lower() == "typeless.exe":
				pids.add(entry.th32ProcessID)
			ok = _kernel32.Process32NextW(snap, ctypes.byref(entry))
	finally:
		_kernel32.CloseHandle(snap)
	return frozenset(pids)

# Returned by _readClipboardText when another program holds the clipboard open.
_BUSY = object()


def _readClipboardText():
	"""Read the clipboard text quickly.
	Returns the text, None when the clipboard holds no text, or _BUSY when it could not be opened."""
	for attempt in range(5):
		if _user32.OpenClipboard(None):
			break
		time.sleep(0.005)
	else:
		return _BUSY
	try:
		if not _user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
			return None
		handle = _user32.GetClipboardData(CF_UNICODETEXT)
		if not handle:
			return None
		ptr = _kernel32.GlobalLock(handle)
		if not ptr:
			return None
		try:
			return ctypes.wstring_at(ptr)
		finally:
			_kernel32.GlobalUnlock(handle)
	finally:
		_user32.CloseClipboard()


class _ClipboardCatcher(threading.Thread):
	"""Typeless puts the dictated text on the clipboard and pastes it.
	This thread catches the first new clipboard text and hands it over once."""

	def __init__(self, onText, seconds):
		super().__init__(daemon=True)
		self.onText = onText
		self.stopFlag = False
		self.deadline = time.time() + seconds
		self.startSeq = _user32.GetClipboardSequenceNumber()
		before = _readClipboardText()
		self.before = None if before is _BUSY else before

	def run(self):
		lastSeq = self.startSeq
		while not self.stopFlag and time.time() < self.deadline:
			seq = _user32.GetClipboardSequenceNumber()
			if seq != lastSeq:
				text = _readClipboardText()
				if text is _BUSY:
					# Its writer still holds the clipboard: look again on the next round.
					time.sleep(0.005)
					continue
				lastSeq = seq
				if text and text.strip() and text != self.before:
					if not self.stopFlag:
						log.info("TypelessAccess: clipboard text caught (%d characters)" % len(text.strip()))
						wx.CallAfter(self.onText, self, text.strip())
					return
				# Typeless may put the old clipboard back very fast: say what we saw.
				if not text:
					what = "empty or not text"
				elif not text.strip():
					what = "only spaces"
				else:
					what = "same text as before the dictation"
				log.info("TypelessAccess: clipboard changed but gave no new text (%s)" % what)
			time.sleep(0.005)
		if not self.stopFlag:
			log.info("TypelessAccess: clipboard watch ended without new text")


def _windowText(hwnd):
	buf = ctypes.create_unicode_buffer(256)
	_user32.GetWindowTextW(hwnd, buf, 256)
	return buf.value


def _windowPid(hwnd):
	pid = wintypes.DWORD()
	_user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
	return pid.value


# pid -> (is it Typeless, when we asked). Windows reuses process ids, so answers expire.
_pidCache = {}


def _pidIsTypeless(pid):
	now = time.time()
	hit = _pidCache.get(pid)
	if hit is not None:
		ttl = PID_TTL_SECONDS if hit[0] else PID_MISS_TTL_SECONDS
		if 0 <= now - hit[1] < ttl:
			return hit[0]
	try:
		name = appModuleHandler.getAppNameFromProcessID(pid)
	except Exception:
		name = ""
	ok = bool(name) and name.lower() == "typeless"
	if len(_pidCache) > 2000:
		_pidCache.clear()
	_pidCache[pid] = (ok, now)
	return ok


def _isTypelessWindow(hwnd):
	return _pidIsTypeless(_windowPid(hwnd))


def _findTypelessWindow(title):
	found = []

	def callback(hwnd, lParam):
		try:
			if _windowText(hwnd) == title and _isTypelessWindow(hwnd):
				found.append(hwnd)
				return False
		except Exception:
			pass
		return True

	_user32.EnumWindows(_EnumWindowsProc(callback), 0)
	return found[0] if found else None


def _statusExpanded(holder, force=False):
	"""True while Typeless shows its large dictation overlay, False when it is the small idle icon,
	None if the Status window is absent. While the window does not exist yet (just after the PC
	starts), the search is repeated only every STATUS_LOOKUP_BACKOFF_SECONDS, so it does not load NVDA."""
	hwnd = holder.get("hwnd")
	if not hwnd or not _user32.IsWindow(hwnd):
		now = time.time()
		if not force and 0 <= now - holder.get("missAt", 0.0) < STATUS_LOOKUP_BACKOFF_SECONDS:
			return None
		hwnd = _findTypelessWindow("Status")
		holder["hwnd"] = hwnd
		if not hwnd:
			holder["missAt"] = now
			return None
	if not _user32.IsWindowVisible(hwnd):
		return False
	rect = wintypes.RECT()
	if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
		return None
	return (rect.right - rect.left) > 200


# One Typeless window and its process id, remembered so the check is cheap.
_tlWindow = [None, 0]


def _typelessAlive():
	"""Is Typeless running? Asked of the process list, so it does not matter whether Typeless
	has created any window yet (right after the PC starts it may have none)."""
	try:
		pids = _typelessPids()
	except Exception:
		pids = None
	if pids is None:
		return _typelessAliveByWindows()
	return bool(pids)


def _typelessAliveByWindows():
	"""Fallback when the process list cannot be read: remember one of its windows and test it."""
	hwnd, pid = _tlWindow
	if hwnd and _user32.IsWindow(hwnd) and _windowPid(hwnd) == pid:
		return True
	_tlWindow[0] = None
	found = []

	def callback(hwnd, lParam):
		try:
			pid = _windowPid(hwnd)
			if _pidIsTypeless(pid):
				found.append((hwnd, pid))
				return False
		except Exception:
			pass
		return True

	_user32.EnumWindows(_EnumWindowsProc(callback), 0)
	if found:
		_tlWindow[0], _tlWindow[1] = found[0]
		return True
	return False


def _collectTexts(obj, out, depth=0, counter=None):
	if counter is None:
		counter = [0]
	if obj is None or depth > 40 or counter[0] > 600:
		return
	counter[0] += 1
	try:
		role = obj.role
		name = obj.name
	except Exception:
		return
	if role in (controlTypes.Role.STATICTEXT, controlTypes.Role.TOOLTIP) and name:
		t = name.strip()
		if t and t not in out:
			out.append(t)
	try:
		child = obj.firstChild
	except Exception:
		child = None
	while child is not None:
		_collectTexts(child, out, depth + 1, counter)
		try:
			child = child.next
		except Exception:
			child = None


def _addedText(old, new):
	"""The part of new that is not in old (common start and end removed)."""
	p = 0
	limit = min(len(old), len(new))
	while p < limit and old[p] == new[p]:
		p += 1
	q = 0
	while q < limit - p and old[len(old) - 1 - q] == new[len(new) - 1 - q]:
		q += 1
	return new[p:len(new) - q].strip()


class GlobalPlugin(globalPluginHandler.GlobalPlugin):

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self._running = True
		self._micOn = False
		self._altDown = None
		self._altClean = True
		# Overlay state sampled just before the tap (Typeless opens the overlay on the key press itself).
		self._altPre = None
		self._altShift = False
		self._altShiftKey = None
		self._altSpace = False
		self._altPressedAt = 0.0
		# Our last "start" came while the overlay was already open: it may really have been a stop.
		self._doubtfulStart = False
		self._comboGap = 0.0  # Shift or Space came this long after right Alt (0: Shift was down first)
		self._altHeld = 0.0  # how long the last right-Alt press lasted
		self._correctedAt = 0.0  # when "stopped" was taken back because Typeless was still listening
		# What the regular checks see: when the last one ran, and since when the overlay has been open.
		self._pollAt = 0.0
		self._overlayOpenAt = None
		# The translation or question that stopped last, while its result has not arrived yet.
		self._pendingKind = None
		self._altOther = False
		self._kind = DICTATE
		self._lastSample = (0.0, None)
		self._tapAnnounce = True
		self._typelessUp = False
		self._tlPids = frozenset()
		self._startedAt = time.time()
		self._altLastPress = 0.0
		# Last time a key hook told us about a right-Alt press (used to tell whether a hook missed a tap).
		self._lastHookPress = 0.0
		self._rawErrors = 0
		self._hookThreadId = 0
		self._llProc = None
		self._hookReinstalls = 0
		# Our own hook stands between the keyboard and Typeless, and Typeless was seen to miss the Shift
		# or Space of right Alt+Shift and right Alt+Space. So it is used only when NVDA's hook cannot see
		# the right Alt key: when Typeless started after NVDA, or when a tap was missed.
		self._ownHookWanted = False
		self._lastAutoRehook = 0.0
		# The focused field that proved slow to read: not read again while it keeps the focus.
		self._slowField = None
		self._lastTap = 0.0
		self._recordingSince = 0.0
		self._recordingCheckAt = 0.0
		self._statusHolder = {}
		self._lastOff = 0.0
		self._tick = 0
		self._seen = set()
		self._pending = {}
		self._lastText = ""
		self._statusHwnd = None
		self._catcher = None
		self._autoRead = True
		# Each dictation gets a number, so late timers of an earlier dictation do nothing.
		self._session = 0
		self._caught = False
		self._startValue = None
		self._startObj = None
		# (when, text, tag, already said again) of our latest announcement.
		self._lastSay = (0.0, "", "", True)
		# A repeat of it is already on its way (NVDA often cancels speech twice in a row).
		self._repeatPending = False
		try:
			import inputCore
			inputCore.decide_handleRawKey.register(self._rawKey)
			log.info("TypelessAccess: Alt tap hook registered")
		except Exception:
			log.debugWarning("Typeless Access: raw key hook unavailable", exc_info=True)
		if pre_speechCanceled is not None:
			try:
				pre_speechCanceled.register(self._onSpeechCanceled)
			except Exception:
				log.debugWarning("Typeless Access: speech cancel hook unavailable", exc_info=True)
		threading.Thread(target=self._watchTypeless, daemon=True).start()
		threading.Thread(target=self._watchKeyState, daemon=True).start()
		threading.Thread(target=self._hookThreadMain, daemon=True).start()
		log.info("TypelessAccess: version %s loaded" % ADDON_VERSION)
		core.callLater(2000, self._poll)

	def terminate(self):
		self._running = False
		try:
			if self._hookThreadId:
				_user32.PostThreadMessageW(self._hookThreadId, WM_QUIT, 0, 0)
		except Exception:
			pass
		try:
			import inputCore
			inputCore.decide_handleRawKey.unregister(self._rawKey)
		except Exception:
			pass
		self._stopCatcher()
		if pre_speechCanceled is not None:
			try:
				pre_speechCanceled.unregister(self._onSpeechCanceled)
			except Exception:
				pass
		super().terminate()

	# ---------- speaking ----------

	def _unpauseSpeech(self):
		"""A Shift tap makes NVDA pause speech, which would swallow the translation start message."""
		try:
			import speech
			speech.pauseSpeech(False)
			log.info("TypelessAccess: speech un-paused before the announcement")
		except Exception:
			log.debugWarning("Typeless Access: could not un-pause speech", exc_info=True)

	def _say(self, text, tag, again=False):
		"""Speak with the highest priority and log it, so the log shows what we asked NVDA to say."""
		if tag == "start" and self._kind == TRANSLATE:
			self._unpauseSpeech()
		log.info("TypelessAccess: say[%s]%s %r" % (tag, " (again)" if again else "", text[:80]))
		self._lastSay = (time.time(), text, tag, again)
		self._repeatPending = False
		try:
			if Spri is not None:
				ui.message(text, speechPriority=Spri.NOW)
				return
		except Exception:
			log.debugWarning("Typeless Access: priority speech failed", exc_info=True)
		ui.message(text)

	def _onSpeechCanceled(self, *args, **kwargs):
		"""NVDA cut speech off. If that happened right after one of our announcements, log it
		and say the announcement once more."""
		try:
			when, text, tag, again = self._lastSay
			age = time.time() - when
			if not self._running or age > SPEECH_CUT_SECONDS:
				return
			log.info("TypelessAccess: NVDA cancelled speech %d ms after say[%s]" % (int(age * 1000), tag))
			# A start announcement is repeated up to twice: Typeless's overlay opening can cut it off.
			limit = 2 if tag == "start" else 1
			if again < limit and not self._repeatPending:
				self._repeatPending = True
				wx.CallAfter(core.callLater, 250, self._repeat, when, text, tag, again + 1)
		except Exception:
			pass

	def _repeat(self, when, text, tag, again):
		"""Say a cut-off announcement again, unless a newer one has been said since."""
		if self._running and self._lastSay[0] == when:
			self._say(text, tag, again)

	# ---------- Status window ----------

	def _statusTexts(self):
		if getNVDAObjectFromEvent is None:
			return []
		hwnd = self._statusHwnd
		if not hwnd or not _user32.IsWindow(hwnd):
			hwnd = _findTypelessWindow("Status")
			self._statusHwnd = hwnd
		if not hwnd:
			return []
		child = _user32.FindWindowExW(hwnd, None, "Chrome_RenderWidgetHostHWND", None)
		target = child or hwnd
		try:
			obj = getNVDAObjectFromEvent(target, OBJID_CLIENT, 0)
		except Exception:
			return []
		out = []
		_collectTexts(obj, out)
		return out

	# ---------- the right-Alt tap ----------

	def _watchTypeless(self):
		"""Keep a cheap flag up to date: is Typeless running? (done off the main thread)"""
		while self._running:
			try:
				self._watchStep()
			except Exception:
				log.debugWarning("Typeless Access: watcher step failed", exc_info=True)
			time.sleep(1.0)

	def _watchStep(self):
		try:
			pids = _typelessPids()
		except Exception:
			pids = None
		if pids is None:
			up = _typelessAliveByWindows()
			pids = self._tlPids if up else frozenset()
		else:
			up = bool(pids)
		old = self._tlPids
		self._tlPids = pids
		wasUp = self._typelessUp
		self._typelessUp = up
		if up and not wasUp:
			log.info("TypelessAccess: Typeless found (%d processes), %.1f seconds after the add-on started" % (len(pids), time.time() - self._startedAt))
			if time.time() - self._startedAt > OWN_HOOK_AFTER_SECONDS:
				self._ownHookWanted = True
			wx.CallAfter(self._onTypelessAppeared)
		# Typeless closed, or was replaced by a new run (an update restarts it): the start/stop
		# state we remember is no longer true, so forget it.
		if old and not up:
			wx.CallAfter(self._onTypelessClosed)
		elif old and up and old.isdisjoint(pids):
			wx.CallAfter(self._onTypelessRestart)

	def _onTypelessAppeared(self):
		"""Typeless just showed up: look for its Status window again at once."""
		if not self._running:
			return
		self._statusHolder.clear()
		self._statusHwnd = None
		# Our key hook is only installed while Typeless runs: install it now, and again later
		# so that it stays in front of the hook Typeless installs while it starts.
		if self._ownHookWanted:
			self._rehook()
			self._scheduleRehook()
		else:
			log.info("TypelessAccess: Typeless was running before NVDA, own key hook not needed")

	def _resetDictation(self):
		"""Forget the dictation state, so the next tap is read as a start."""
		self._micOn = False
		self._kind = DICTATE
		self._session += 1
		self._stopCatcher()

	def _onTypelessRestart(self):
		"""Typeless was replaced by a new run (an update restarts it)."""
		if not self._running:
			return
		log.info("TypelessAccess: Typeless restarted, dictation state reset")
		self._ownHookWanted = True
		self._scheduleRehook()
		self._resetDictation()

	def _onTypelessClosed(self):
		"""Typeless closed: forget the dictation state and remove our key hook,
		so that keys typed in other programs do not pass through the add-on."""
		if not self._running:
			return
		log.info("TypelessAccess: Typeless closed, dictation state reset, key hook removed")
		self._resetDictation()
		self._unhook()

	def _rawKey(self, vkCode=None, scanCode=None, extended=None, pressed=None, **kw):
		"""Typeless 2.11 starts and stops dictation with a quick tap of the right Alt key
		(it no longer updates the Windows microphone record). Spot a lone right-Alt tap.
		Runs on NVDA's keyboard hook thread, so it only notes the time and hands over."""
		try:
			isAlt = vkCode == VK_RMENU
			if isAlt and pressed:
				self._lastHookPress = time.time()
			if pressed:
				if isAlt:
					pressTime = time.time()
					if self._altDown is not None and pressTime - self._altLastPress > ALT_STALE_SECONDS:
						# The release of an earlier press never reached us (NVDA froze, or the key went up
						# somewhere else). Without this the next tap is swallowed and start/stop flip.
						log.info("TypelessAccess: forgot a right-Alt press whose release was lost")
						self._altDown = None
					self._altLastPress = pressTime
					if self._altDown is None:
						self._altDown = time.time()
						self._altClean = True
						self._altShift = False
						self._altSpace = False
						self._altOther = False
						# Shift can also be held down first, and right Alt pressed after it.
						for key in (0xA1, 0xA0):
							if _user32.GetAsyncKeyState(key) & 0x8000:
								self._altShift = True
								self._altShiftKey = key
								self._altClean = False
								self._comboGap = 0.0
								break
						self._altPre = self._sampleOverlay()
				else:
					self._altClean = False
					if self._altDown is not None:
						if vkCode in SHIFT_KEYS + (VK_SPACE,) and not self._altShift and not self._altSpace:
							self._comboGap = time.time() - self._altDown
						if vkCode in SHIFT_KEYS:
							self._altShift = True
							self._altShiftKey = vkCode
						elif vkCode == VK_SPACE:
							self._altSpace = True
						else:
							self._altOther = True
			elif isAlt:
				down = self._altDown
				clean = self._altClean
				self._altDown = None
				if down is not None:
					self._altPressedAt = down
					self._altHeld = time.time() - down
				now = time.time()
				if (down is not None and self._altShift != self._altSpace and not self._altOther
						and (now - down) < TRANSLATE_HOLD_MAX_SECONDS):
					wx.CallAfter(self._comboStart, TRANSLATE if self._altShift else ASK, now, self._altPre)
					return True
				if down is not None and clean and (now - down) < TAP_MAX_SECONDS:
					wx.CallAfter(self._altTap, now, self._altPre)
		except Exception:
			if self._rawErrors < 5:
				self._rawErrors += 1
				log.info("TypelessAccess: error in the key hook handler", exc_info=True)
		return True

	def _watchKeyState(self):
		"""A second, independent eye on the right Alt key: it asks Windows for the key state
		a hundred times a second (off the main thread). If NVDA's key hook never reported the
		tap (another program's hook sits in front of it, or NVDA missed it), this watcher hands the tap
		over itself, so the add-on keeps working."""
		down = False
		pressAt = 0.0
		pre = None
		space = False
		while self._running:
			try:
				state = bool(_user32.GetAsyncKeyState(VK_RMENU) & 0x8000)
				now = time.time()
				if state and not down:
					down = True
					pressAt = now
					pre = self._sampleOverlay()
					space = False
				if state and _user32.GetAsyncKeyState(VK_SPACE) & 0x8000:
					space = True
				elif not state and down:
					down = False
					held = now - pressAt
					hookSaw = self._lastHookPress >= pressAt - 0.25
					shift = bool(_user32.GetAsyncKeyState(0x10) & 0x8000)
					if not hookSaw and held < TAP_MAX_SECONDS and not shift and self._typelessUp:
						log.info("TypelessAccess: the key hook missed this tap, handled by the key state watcher")
						if space:
							wx.CallAfter(self._comboStart, ASK, pressAt, pre)
						else:
							wx.CallAfter(self._altTap, pressAt, pre)
						# Windows may have removed our hook without telling us: put it back.
						if now - self._lastAutoRehook > AUTO_REHOOK_SECONDS:
							self._lastAutoRehook = now
							log.info("TypelessAccess: installing the key hook again on its own")
							self._ownHookWanted = True
							self._rehook()
			except Exception:
				if self._rawErrors < 5:
					self._rawErrors += 1
					log.info("TypelessAccess: error in the key state watcher", exc_info=True)
			# While Typeless is not running there is no tap to catch: look far less often.
			time.sleep(0.01 if (self._typelessUp or down) else 0.25)

	# ---------- our own key hook ----------

	def _hookThreadMain(self):
		"""Runs the add-on's own keyboard hook on a thread with a message loop. Typeless takes the
		right-Alt key before NVDA when it starts after NVDA (the hook installed last is called first).
		So the hook is installed again a few seconds after Typeless appears, which puts it in front."""
		try:
			proc = _HOOKPROC(self._llCallback)
			self._llProc = proc
			msg = wintypes.MSG()
			_user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)  # creates this thread's message queue
			# Only now can other threads post to this thread.
			self._hookThreadId = _kernel32.GetCurrentThreadId()
			module = _kernel32.GetModuleHandleW(None)
			# The hook is installed when Typeless is found (WM_REHOOK), and removed when it closes.
			handle = None
			if self._typelessUp and self._ownHookWanted:
				handle = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, proc, module, 0)
				log.info("TypelessAccess: own key hook installed (%s)" % ("ok" if handle else "FAILED, error %d" % ctypes.get_last_error()))
			while self._running:
				result = _user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
				if result <= 0:
					break
				if msg.message == WM_REHOOK:
					if handle:
						_user32.UnhookWindowsHookEx(handle)
					handle = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, proc, module, 0)
					self._hookReinstalls += 1
					log.info("TypelessAccess: own key hook installed again, number %d (%s)" % (self._hookReinstalls, "ok" if handle else "FAILED"))
				elif msg.message == WM_UNHOOK:
					if handle:
						_user32.UnhookWindowsHookEx(handle)
						handle = None
						log.info("TypelessAccess: own key hook removed")
			if handle:
				_user32.UnhookWindowsHookEx(handle)
		except Exception:
			log.info("TypelessAccess: own key hook thread failed", exc_info=True)

	def _llCallback(self, nCode, wParam, lParam):
		"""Called by Windows for every key. Passes it on to the same tap logic NVDA's hook feeds,
		and always lets the key continue."""
		try:
			if nCode == 0 and self._running:
				kb = ctypes.cast(lParam, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
				if not (kb.flags & LLKHF_INJECTED):
					pressed = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
					self._rawKey(vkCode=kb.vkCode, scanCode=kb.scanCode, extended=bool(kb.flags & LLKHF_EXTENDED), pressed=pressed)
		except Exception:
			pass
		return _user32.CallNextHookEx(None, nCode, wParam, lParam)

	def _rehook(self):
		if self._running and self._hookThreadId:
			_user32.PostThreadMessageW(self._hookThreadId, WM_REHOOK, 0, 0)

	def _unhook(self):
		if self._running and self._hookThreadId:
			_user32.PostThreadMessageW(self._hookThreadId, WM_UNHOOK, 0, 0)

	def _scheduleRehook(self):
		"""Typeless installs its own key hook when it starts: install ours again after it."""
		for delay in (5000, 15000, 40000, 90000):
			core.callLater(delay, self._delayedRehook)

	def _delayedRehook(self):
		# Typeless may have closed in the meantime: then the hook stays off.
		if self._typelessUp and self._ownHookWanted:
			self._rehook()

	@script(
		description="Typeless: تشغيل أو إيقاف مراقب المفاتيح الإضافي",
		gesture="kb:NVDA+alt+k",
		category=CATEGORY,
	)
	def script_reinstallKeyHook(self, gesture):
		self._ownHookWanted = not self._ownHookWanted
		if self._ownHookWanted:
			self._rehook()
			ui.message("مراقب المفاتيح الإضافي مفعل")
		else:
			self._unhook()
			ui.message("مراقب المفاتيح الإضافي متوقف")

	def _sampleOverlay(self):
		"""Overlay state right now, cheap enough for the keyboard hook. Falls back to the last poll sample."""
		try:
			hwnd = self._statusHolder.get("hwnd")
			if hwnd and _user32.IsWindow(hwnd):
				state = _statusExpanded(self._statusHolder)
				self._lastSample = (time.time(), state)
				return state
		except Exception:
			pass
		t, state = self._lastSample
		if time.time() - t < 2.0:
			return state
		return None

	def _comboStart(self, kind, eventTime, pre):
		"""Right Alt held with a quick Shift or Space, both released: Typeless starts a translation
		or listens to a request (Ask anything).
		The announcement must be immediate (later ones were not heard, like a normal tap's).
		Windows also uses Alt+Shift to switch the keyboard layout, so a moment later we check
		that the Typeless overlay really opened and take the announcement back if it did not."""
		if not self._running or not self._typelessUp:
			return
		# The answer to an earlier question can still be on the overlay: a new question is allowed then.
		if self._micOn or (pre is True and kind == TRANSLATE):
			log.info("TypelessAccess: %s keys ignored (dictation already on = %s, overlay before = %s)" % (kind, self._micOn, pre))
			return
		self._lastTap = eventTime
		self._micOn = True
		self._kind = kind
		self._recordingSince = eventTime
		if kind == TRANSLATE:
			side = {0xA0: "left", 0xA1: "right"}.get(self._altShiftKey, "unknown")
			log.info("TypelessAccess: Alt+Shift -> translation started (announced at once, %s Shift)" % side)
		else:
			log.info("TypelessAccess: Alt+Space -> Ask anything started (announced at once)")
		log.info("TypelessAccess: right Alt was held %d ms, the second key came %d ms after it (0: before it), own hook %s" % (self._altHeld * 1000, self._comboGap * 1000, "on" if self._ownHookWanted else "off"))
		self._onMicChange(True)
		core.callLater(TRANSLATE_CONFIRM_MS + 300, self._confirmCombo, eventTime)

	def _confirmCombo(self, eventTime, attempt=0):
		kind = self._kind
		if not self._running or kind == DICTATE or not self._micOn or eventTime != self._recordingSince:
			return
		try:
			state = _statusExpanded(self._statusHolder, force=True)
		except Exception:
			state = None
		texts = self._logOverlay("%s, 1 second after the start" % kind)
		# The overlay names the mode. "Thinking" is always there in the English interface: without it
		# the interface is in another language, and nothing can be concluded.
		if state is True and "Thinking" in texts and not any(t.startswith(MODE_TEXTS[kind]) for t in texts):
			# Typeless missed the Shift or Space and is taking plain dictation.
			log.info("TypelessAccess: Typeless started a dictation instead of %s" % kind)
			self._kind = DICTATE
			if self._tapAnnounce:
				self._say(INSTEAD_TEXTS[kind], "start")
			return
		if state is True:
			log.info("TypelessAccess: %s confirmed, the overlay is open" % kind)
			return
		if kind == ASK and attempt == 0:
			# Not seen in testing yet how fast its overlay opens: look once more before taking it back.
			core.callLater(1000, self._confirmCombo, eventTime, 1)
			return
		log.info("TypelessAccess: %s did not open the Typeless overlay (%s), announcement withdrawn" % (kind, state))
		if kind == ASK:
			self._logWindows()
		self._micOn = False
		self._kind = DICTATE
		self._session += 1
		self._stopCatcher()
		ui.message(FAILED_TEXTS[kind])

	def _logWindows(self, session=None):
		"""Note the visible Typeless windows (title and size only) in the NVDA log: it shows where
		Typeless puts an answer."""
		if not self._running or (session is not None and session != self._session):
			return
		found = []

		def callback(hwnd, lParam):
			try:
				if _user32.IsWindowVisible(hwnd) and _isTypelessWindow(hwnd):
					rect = wintypes.RECT()
					_user32.GetWindowRect(hwnd, ctypes.byref(rect))
					found.append("%r %dx%d" % (_windowText(hwnd), rect.right - rect.left, rect.bottom - rect.top))
			except Exception:
				pass
			return True

		try:
			_user32.EnumWindows(_EnumWindowsProc(callback), 0)
			log.info("TypelessAccess: visible Typeless windows: %s" % "; ".join(found))
		except Exception:
			log.debugWarning("Typeless Access: window list failed", exc_info=True)

	def _openedByThisPress(self, eventTime):
		"""Typeless can open its overlay before we get to look at it on the key press. The regular
		checks tell the difference: they saw it closed just before the press."""
		pressed = self._altPressedAt if 0 <= eventTime - self._altPressedAt < TAP_MAX_SECONDS + 0.5 else eventTime
		if self._pollAt < pressed - 1.0:
			return False  # no recent check (NVDA was busy): nothing to compare with
		return self._overlayOpenAt is None or self._overlayOpenAt >= pressed

	def _logOverlay(self, when):
		"""Note the size and short texts of the Typeless overlay in the NVDA log. Returns its texts."""
		texts = []
		try:
			hwnd = self._statusHolder.get("hwnd")
			rect = wintypes.RECT()
			_user32.GetWindowRect(hwnd, ctypes.byref(rect))
			texts = self._statusTexts()
			log.info("TypelessAccess: overlay %s: %dx%d, texts %s" % (when, rect.right - rect.left, rect.bottom - rect.top, [t[:25] for t in texts[:6]]))
		except Exception:
			log.debugWarning("Typeless Access: overlay not readable", exc_info=True)
		return texts

	def _verifyStart(self, eventTime, attempt=0):
		"""Typeless sometimes does not react to a tap: then "dictation started" was not true. Say so,
		and do not take the next tap for a stop."""
		if not self._running or not self._micOn or self._kind != DICTATE or self._recordingSince != eventTime:
			return
		try:
			state = _statusExpanded(self._statusHolder, force=True)
		except Exception:
			state = None
		if state is not False:
			return
		if attempt == 0:
			core.callLater(700, self._verifyStart, eventTime, 1)
			return
		self._logOverlay("after a start that Typeless did not make")
		log.info("TypelessAccess: Typeless did not start on that tap, announcement withdrawn")
		self._micOn = False
		self._session += 1
		self._stopCatcher()
		if self._tapAnnounce:
			self._say(FAILED_TEXTS[DICTATE], "stop")

	def _verifyStop(self, eventTime, attempt=0):
		"""Did Typeless really stop? If its overlay is still open with no text long after a plain
		dictation ended, it did not react to that tap and is still listening."""
		if not self._running or self._micOn or self._caught or self._lastTap != eventTime:
			return
		if (self._pendingKind or DICTATE) != DICTATE:
			return
		try:
			if _statusExpanded(self._statusHolder, force=True) is not True:
				return
		except Exception:
			return
		if attempt == 0:
			core.callLater(3000, self._verifyStop, eventTime, 1)
			return
		log.info("TypelessAccess: Typeless is still listening after that tap, state corrected")
		self._micOn = True
		self._kind = DICTATE
		self._pendingKind = None
		self._recordingSince = eventTime
		self._correctedAt = time.time()
		self._recordingCheckAt = time.time() + RECORDING_CHECK_SECONDS
		self._ensureCatcher()
		if self._tapAnnounce:
			self._say("ما زال Typeless يستمع", "start")

	def _altTap(self, eventTime=None, pre=None):
		if not self._running:
			return
		if eventTime is None:
			eventTime = time.time()
		if not self._typelessUp:
			# The background check can be up to a second behind (right after Typeless starts):
			# ask again now instead of dropping the tap, which would flip start and stop.
			try:
				if _typelessAlive():
					self._typelessUp = True
			except Exception:
				pass
		if not self._typelessUp:
			log.info("TypelessAccess: right-Alt tap ignored, Typeless is not running (%.0f seconds after the add-on started)" % (time.time() - self._startedAt))
			return
		# Debounce on the time of the key press itself, not on when we got round to handling it.
		if eventTime - self._lastTap < TAP_DEBOUNCE_SECONDS:
			log.info("TypelessAccess: right-Alt tap ignored (too close to the previous one)")
			return
		self._lastTap = eventTime
		before = self._micOn
		if pre is True and not self._micOn and self._openedByThisPress(eventTime):
			log.info("TypelessAccess: the overlay opened with this very press, so it was closed before it")
			pre = False
		log.info("TypelessAccess: tap, overlay before the press = %s, add-on state = %s, held %d ms, own hook %s" % (pre, self._micOn, self._altHeld * 1000, "on" if self._ownHookWanted else "off"))
		if (not self._micOn and self._pendingKind and self._lastOff and not self._caught and pre is True
				and 0 <= eventTime - self._lastOff < RESULT_WAIT_SECONDS):
			log.info("TypelessAccess: tap while the result (%s) is still being processed, read as its stop again" % self._pendingKind)
			self._ensureCatcher()
			if self._tapAnnounce:
				tones.beep(440, 70)
				self._say(STOP_TEXTS[self._pendingKind], "stop")
			core.callLater(3000, self._verifyStop, eventTime)
			return
		if not self._micOn and eventTime - self._lastOff > OVERLAY_RESYNC_SECONDS:
			# We think dictation is off, long after the last stop. If the Typeless overlay is open,
			# a start tap was lost (for example while NVDA froze): this tap is really the stop.
			try:
				if pre is True:
					log.info("TypelessAccess: Typeless overlay was already open before this tap, but the add-on thought dictation was off, so this tap is read as a stop")
					self._micOn = True
					self._recordingSince = eventTime - 10.0
					before = True
			except Exception:
				pass
		if self._micOn and eventTime - self._recordingSince > 2.5:
			# Typeless may have ended the dictation by itself (its overlay is closed again).
			try:
				if pre is False:
					self._micOn = False
					self._kind = DICTATE
					self._stopCatcher()
			except Exception:
				pass
		if not self._micOn:
			self._micOn = True
			self._recordingSince = eventTime
			self._doubtfulStart = pre is True
			log.info("TypelessAccess: right-Alt tap -> start (was %s)" % before)
			self._onMicChange(True)
			core.callLater(700, self._verifyStart, eventTime)
		else:
			self._micOn = False
			log.info("TypelessAccess: right-Alt tap -> stop")
			self._onMicChange(False)
			core.callLater(3000, self._verifyStop, eventTime)

	@script(
		description="Typeless: تشغيل أو إيقاف إعلان بدء الإملاء وتوقفه عند نقر Alt الأيمن",
		gesture="kb:NVDA+alt+a",
		category=CATEGORY,
	)
	def script_toggleTapAnnounce(self, gesture):
		self._tapAnnounce = not self._tapAnnounce
		ui.message("إعلان الإملاء مفعل" if self._tapAnnounce else "إعلان الإملاء متوقف")

	# ---------- polling ----------

	def _poll(self):
		if not self._running:
			return
		try:
			now = time.time()
			if self._typelessUp:
				try:
					state = _statusExpanded(self._statusHolder)
					self._lastSample = (now, state)
					self._pollAt = now
					if state is not True:
						self._overlayOpenAt = None
					elif self._overlayOpenAt is None:
						self._overlayOpenAt = now
						if not self._ownHookWanted and now - self._lastHookPress > 3.0:
							log.info("TypelessAccess: the overlay opened but no right-Alt press was seen, installing our own key hook")
							self._ownHookWanted = True
							self._rehook()
				except Exception:
					pass
			if self._micOn:
				catcher = self._catcher
				if catcher is not None:
					# Keep watching the clipboard for as long as the dictation lasts.
					catcher.deadline = now + CAPTURE_SECONDS
				if now >= self._recordingCheckAt:
					self._checkStillRecording(now)
			elif (now - self._lastOff) < AFTER_STOP_SECONDS and not self._caught:
				# (Reading the overlay keeps Typeless busy: not done any more once the text has arrived.)
				self._tick += 1
				if self._tick % 2 == 0:
					self._checkStatus()
		except Exception:
			log.debugWarning("Typeless Access poll error", exc_info=True)
		core.callLater(POLL_MS, self._poll)

	def _checkStillRecording(self, now):
		"""A long time without a second tap: a long dictation, or we missed the end of it?"""
		expanded = None
		try:
			expanded = _statusExpanded(self._statusHolder, force=True)
		except Exception:
			pass
		if expanded is True and now - self._recordingSince < RECORDING_MAX_SECONDS:
			# The overlay is still open: the user is still dictating. Look again later.
			self._recordingCheckAt = now + 5
			return
		# The dictation ended without us seeing it. Forget it quietly: there is nothing to announce.
		log.info("TypelessAccess: no second tap, dictation state reset")
		self._micOn = False
		self._kind = DICTATE
		self._stopCatcher()

	# ---------- catching the dictated text ----------

	def _stopCatcher(self):
		if self._catcher is not None:
			self._catcher.stopFlag = True
			self._catcher = None

	def _startCatcher(self):
		self._stopCatcher()
		try:
			self._catcher = _ClipboardCatcher(self._onCaughtText, CAPTURE_SECONDS)
			self._catcher.start()
		except Exception:
			log.debugWarning("Typeless Access: clipboard catcher failed", exc_info=True)
			self._catcher = None

	def _ensureCatcher(self):
		"""Make sure the clipboard is being watched for the next CAPTURE_SECONDS."""
		catcher = self._catcher
		if catcher is not None and catcher.is_alive() and not catcher.stopFlag:
			catcher.deadline = time.time() + CAPTURE_SECONDS
			# The thread may have ended just before the new deadline was set.
			if catcher.is_alive():
				return
		self._startCatcher()

	def _prepareCapture(self, session, first=True):
		"""The slow part of starting: watch the clipboard and remember the field text.
		When no editable field has the focus yet (the Typeless overlay may hold it for a moment),
		look once more shortly after."""
		if not self._running or session != self._session or not self._micOn:
			return
		if first:
			self._startCatcher()
		slow = False
		try:
			focus = api.getFocusObject()
			knownSlow = self._slowField is not None and focus == self._slowField
		except Exception:
			knownSlow = False
		if knownSlow:
			# This field was slow to read before (a very large document): reading it again would
			# freeze NVDA at the start of every dictation.
			log.info("TypelessAccess: focused field is known to be slow, field fallback off")
			obj, value = None, None
			slow = True
		else:
			started = time.time()
			obj, value = self._focusField()
			if value is not None and time.time() - started > SLOW_FIELD_SECONDS:
				# Reading this field is slow: remember it, so it is not read again while it has the focus.
				log.info("TypelessAccess: focused field is slow to read, field fallback off while it has the focus")
				self._slowField = obj
				obj, value = None, None
				slow = True
		if session == self._session:
			self._startObj = obj
			self._startValue = value
			if value is None and not slow:
				if first:
					log.info("TypelessAccess: no readable editable field at the start, looking again shortly")
					core.callLater(400, self._prepareCapture, session, False)
				else:
					log.info("TypelessAccess: no readable editable field in focus, field fallback off for this dictation")

	def _focusField(self):
		"""The focused editable field and its whole text, or (None, None)."""
		try:
			obj = api.getFocusObject()
			if obj is None or controlTypes.State.EDITABLE not in obj.states:
				return None, None
			return obj, obj.makeTextInfo(textInfos.POSITION_ALL).text
		except Exception:
			return None, None

	def _fieldFallback(self, session, attempt=0):
		"""If the clipboard never showed the text, read what was added to the focused field."""
		if not self._running or session != self._session or self._caught:
			return
		old = self._startValue
		startObj = self._startObj
		if old is None or startObj is None:
			if attempt == 0:
				log.info("TypelessAccess: field fallback unavailable (no field text was saved at the start)")
			return
		obj, new = self._focusField()
		try:
			same = obj is not None and obj == startObj
		except Exception:
			same = False
		if not same or new is None:
			# The focus moved to another place: comparing the two texts would mean nothing.
			log.info("TypelessAccess: field fallback stopped (focus moved or field not readable), check %d" % (attempt + 1))
			return
		added = _addedText(old, new) if new != old else ""
		if not added:
			if attempt < len(FALLBACK_DELAYS) - 1:
				core.callLater(FALLBACK_DELAYS[attempt + 1], self._fieldFallback, session, attempt + 1)
			else:
				log.info("TypelessAccess: no new text found in the field after %d checks, nothing was read" % len(FALLBACK_DELAYS))
			return
		log.info("TypelessAccess: new field text found (%d characters, check %d)" % (len(added), attempt + 1))
		self._caught = True
		self._lastText = added
		self._stopCatcher()
		if self._autoRead:
			self._say(added, "text-field")

	def _onCaughtText(self, catcher, text):
		if not self._running:
			return
		if catcher is self._catcher:
			self._catcher = None
			self._caught = True
		now = time.time()
		if self._micOn and (now - self._lastOff > LATE_TEXT_SECONDS or now - self._correctedAt < SWAPPED_TEXT_SECONDS):
			try:
				overlayOpen = _statusExpanded(self._statusHolder, force=True)
			except Exception:
				overlayOpen = None
			swapped = 0 <= now - self._correctedAt < SWAPPED_TEXT_SECONDS or self._doubtfulStart and self._kind == DICTATE and now - self._recordingSince < SWAPPED_TEXT_SECONDS
			if (overlayOpen is True or self._kind == ASK) and not swapped:
				# (Ask anything copies the selected text itself when it starts.)
				# Typeless is still recording, so this text did not come from Typeless:
				# the user copied something. Do not read it, and keep watching for the dictation.
				log.info("TypelessAccess: clipboard changed during the dictation (a copy by the user), ignored")
				if catcher is self._catcher or self._catcher is None:
					self._caught = False
					self._startCatcher()
				return
			# Typeless pastes the text only when a dictation ends, so text arriving while we think
			# dictation is running means we are out of step (a tap was lost): reset to "stopped".
			log.info("TypelessAccess: dictated text arrived while the add-on thought dictation was running, state reset to stopped")
			self._micOn = False
			self._kind = DICTATE
			self._lastOff = now
			self._caught = True
		# (Text from an older watcher is still worth reading, but it does not settle this dictation.)
		self._lastText = text
		if self._autoRead:
			self._say(text, "text-clipboard")
		else:
			log.info("TypelessAccess: text caught but automatic reading is off")

	def _onMicChange(self, on):
		announce = self._tapAnnounce
		if on:
			self._session += 1
			self._caught = False
			self._pendingKind = None
			self._startValue = None
			self._startObj = None
			self._seen = set()
			self._pending = {}
			self._recordingCheckAt = time.time() + RECORDING_CHECK_SECONDS
			if announce:
				tones.beep(880, 70)
				log.info("TypelessAccess: start tones played")
				if self._kind == TRANSLATE:
					# A second, higher tone marks translation, in case the speech is cut off.
					tones.beep(1175, 70)
				elif self._kind == ASK:
					# A second, lower tone marks a question.
					tones.beep(660, 70)
				self._say(START_TEXTS[self._kind], "start")
			else:
				log.info("TypelessAccess: start announcement is off (NVDA+Alt+A)")
			core.callLater(60, self._prepareCapture, self._session)
		else:
			if announce:
				tones.beep(440, 70)
				self._say(STOP_TEXTS[self._kind], "stop")
			else:
				log.info("TypelessAccess: stop announcement is off (NVDA+Alt+A)")
			self._pendingKind = self._kind
			if self._kind == ASK:
				for delay in (3000, 9000):
					core.callLater(delay, self._logWindows, self._session)
			self._kind = DICTATE
			self._lastOff = time.time()
			self._ensureCatcher()
			core.callLater(FALLBACK_DELAYS[0], self._fieldFallback, self._session, 0)

	# ---------- texts of the Status window after dictation ----------

	def _checkStatus(self):
		texts = self._statusTexts()
		self._pending = {t: c for t, c in self._pending.items() if t in texts}
		ripe = []
		for t in texts:
			if t in self._seen:
				continue
			c = self._pending.get(t, 0) + 1
			self._pending[t] = c
			if c >= RIPE_POLLS:
				ripe.append(t)
		if not ripe:
			return
		for t in ripe:
			self._seen.add(t)
			self._pending.pop(t, None)
		self._announceRipe(ripe, texts)

	def _announceRipe(self, ripe, allTexts):
		if any("Copy last transcript" in t for t in ripe):
			candidates = [
				t for t in allTexts
				if "Copy last transcript" not in t and t not in KNOWN
			]
			transcript = max(candidates, key=len) if candidates else ""
			for t in allTexts:
				self._seen.add(t)
			if transcript:
				self._lastText = transcript
				ui.message("ظهرت رسالة نسخ آخر نص: " + transcript + ". للنسخ اضغط NVDA مع Alt مع C")
			else:
				ui.message("ظهرت رسالة نسخ آخر نص")
			return
		spoken = []
		for t in ripe:
			if t in KNOWN:
				if t == "Thinking" and self._caught:
					# The dictated text was already read: saying "processing" now is out of order.
					log.info("TypelessAccess: processing message skipped, the text was already read")
					continue
				if KNOWN[t]:
					spoken.append(KNOWN[t])
				continue
			if any(t != o and t in o for o in ripe):
				continue
			spoken.append(t)
		if not spoken:
			return
		message = " ".join(spoken)
		longText = " ".join(s for s in spoken if s not in KNOWN.values())
		if longText:
			self._lastText = longText
			self._pendingKind = None
		ui.message(message)

	# ---------- scripts ----------

	@script(
		description="Typeless: الإعلان عن حالة الإملاء وما في الشريط العائم",
		gesture="kb:NVDA+alt+t",
		category=CATEGORY,
	)
	def script_reportStatus(self, gesture):
		on = bool(self._micOn)
		if not _typelessAlive():
			state = "لم أجد Typeless"
		elif on:
			state = "Typeless يستمع الآن"
		else:
			state = "Typeless متوقف"
		texts = [t for t in self._statusTexts() if t not in KNOWN or KNOWN.get(t)]
		texts = [KNOWN.get(t) or t for t in texts]
		if texts and on:
			ui.message(state + ". " + " ".join(texts))
		else:
			ui.message(state)

	@script(
		description="Typeless: قراءة آخر نص محفوظ (آخر نص مُملى أو آخر جواب)",
		gesture="kb:NVDA+alt+l",
		category=CATEGORY,
	)
	def script_readLast(self, gesture):
		if self._lastText:
			ui.message(self._lastText)
		else:
			ui.message("لا يوجد نص محفوظ بعد")

	@script(
		description="Typeless: تشغيل أو إيقاف القراءة التلقائية للنص بعد الإملاء",
		gesture="kb:NVDA+alt+r",
		category=CATEGORY,
	)
	def script_toggleAutoRead(self, gesture):
		self._autoRead = not self._autoRead
		ui.message("القراءة التلقائية مفعلة" if self._autoRead else "القراءة التلقائية متوقفة")

	@script(
		description="Typeless: نسخ آخر نص محفوظ إلى الحافظة",
		gesture="kb:NVDA+alt+c",
		category=CATEGORY,
	)
	def script_copyLast(self, gesture):
		if not self._lastText:
			ui.message("لا يوجد نص محفوظ بعد")
			return
		try:
			catcher = self._catcher
			if catcher is not None:
				# Our own copy must not be taken for a new dictation.
				catcher.before = self._lastText
			api.copyToClip(self._lastText)
			ui.message("نُسخ آخر نص")
		except Exception:
			ui.message("تعذر النسخ")

	# ---------- Stats from anywhere ----------

	def _mainRoot(self):
		if getNVDAObjectFromEvent is None:
			return None
		hwnd = _findTypelessWindow("Typeless")
		if not hwnd:
			return None
		child = _user32.FindWindowExW(hwnd, None, "Chrome_RenderWidgetHostHWND", None)
		try:
			return getNVDAObjectFromEvent(child or hwnd, OBJID_CLIENT, 0)
		except Exception:
			return None

	def _statsNow(self):
		import appModules.typeless as tl
		root = self._mainRoot()
		if root is None:
			return None, None
		return tl, tl._statsSummary(root)

	@script(
		description="Typeless: قراءة الإحصاءات من أي مكان بدون فتح التطبيق",
		gesture="kb:NVDA+alt+9",
		category=CATEGORY,
	)
	def script_statsAnywhere(self, gesture):
		self._statsAnywhere()

	def _statsAnywhere(self, attempt=0):
		try:
			tl, parts = self._statsNow()
		except Exception:
			log.debugWarning("TypelessAccess stats anywhere", exc_info=True)
			ui.message("تعذرت قراءة الإحصاءات")
			return
		if tl is None:
			ui.message("نافذة Typeless الرئيسية غير مفتوحة. افتحها ثم أعد المحاولة")
			return
		if parts:
			ui.message("، ".join(parts))
			return
		if attempt == 0:
			# The Settings dialog hides the page behind it: close it, then look again.
			try:
				closed = tl._closeSettingsDialog(self._mainRoot())
			except Exception:
				closed = None
				log.debugWarning("TypelessAccess close dialog", exc_info=True)
			if closed:
				core.callLater(900, self._statsAnywhere, 1)
				return
		# Not on the Home page: open it in the background, then try again.
		opened = False
		try:
			collector = tl._Collector()
			collector.walk(self._mainRoot())
			for item in collector.items:
				if item["key"] == "home":
					item["obj"].doAction()
					opened = True
					break
		except Exception:
			log.debugWarning("TypelessAccess open home", exc_info=True)
		if not opened:
			ui.message("لم أجد الإحصاءات. افتح الصفحة الرئيسية")
			return
		ui.message("أفتح الصفحة الرئيسية")

		def retry():
			try:
				tl2, parts2 = self._statsNow()
			except Exception:
				parts2 = []
			ui.message("، ".join(parts2) if parts2 else "لم أجد الإحصاءات")

		core.callLater(1500, retry)
