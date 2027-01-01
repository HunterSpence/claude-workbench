#!/usr/bin/env python3
"""hidden_desktop.py CMD [ARGS...]: run a program on its own Windows desktop that is never shown, wait, return its exit code.

WARNING: malware uses hidden desktops too, so company endpoint protection may flag or stop this. On a managed PC ask IT first,
and prefer a headless browser, which needs none of this. Nothing in the kit starts it.

Why it exists: a browser window parked off-screen still draws its translate, notification and sign-in bubbles on the visible
screen and takes the keyboard focus. On a separate desktop neither can happen, and the browser keeps a real window.
Children inherit the desktop, so wrapping a script covers every program it starts:
  py -3 tools/hidden-desktop/hidden_desktop.py py -3 my_browser_test.py
In a script of your own: call hidden_desktop.hide_me() first thing under __main__; it re-runs the script over there.
Needs pywin32. Off Windows the program just runs normally. Not for a window a person must see, such as a sign-in.
"""
import os
import subprocess
import sys

NAME = "wb-hidden"
FLAG = "WB_HIDDEN_DESKTOP"  # set in the re-run, so hide_me() runs once


def hide_me():
    if os.name == "nt" and not os.environ.get(FLAG):
        os.environ[FLAG] = "1"
        if sys.stdout:  # None under pythonw
            sys.stdout.flush()
        sys.exit(main([sys.executable, *sys.orig_argv[1:]]))


def main(cmd):
    if os.name != "nt":
        return subprocess.call(cmd)
    import msvcrt, pywintypes, win32con, win32event, win32job, win32process, win32service
    desk = win32service.CreateDesktop(NAME, 0, win32con.GENERIC_ALL, None)  # noqa: F841 - opens it when it exists; held until we return
    job = win32job.CreateJobObject(None, "")  # closing it (we exit, or are killed by a timeout) ends the program and its browser
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | win32job.JOB_OBJECT_LIMIT_BREAKAWAY_OK
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
    si = win32process.STARTUPINFO()
    si.lpDesktop = "WinSta0\\" + NAME
    si.dwFlags = win32con.STARTF_USESTDHANDLES
    std = []
    for fd in (0, 1, 2):
        try:
            h = msvcrt.get_osfhandle(fd)
            os.set_handle_inheritable(h, True)
        except OSError:  # no such stream (pythonw)
            h = 0
        std.append(h)
    si.hStdInput, si.hStdOutput, si.hStdError = std
    try:
        ph, th, _, _ = win32process.CreateProcess(None, subprocess.list2cmdline(cmd), None, None, True, win32con.CREATE_SUSPENDED, None, None, si)
    except pywintypes.error as e:
        sys.exit(f"hidden_desktop: {cmd[0]}: {e.strerror}")
    win32job.AssignProcessToJobObject(job, ph)
    win32process.ResumeThread(th)
    win32event.WaitForSingleObject(ph, win32event.INFINITE)
    return win32process.GetExitCodeProcess(ph)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
