"""Windows only. A single sign-in, no stored passwords, drive mappings or shell."""
import ctypes as c
from ctypes import wintypes as w
import json
import sys


class Resource(c.Structure):
    _fields_=[(k,w.DWORD) for k in ("scope","type","display","usage")]+[
        (k,w.LPWSTR) for k in ("local","remote","comment","provider")]


def check(share,name,password):
    if not password or "\0" in password:
        return False
    adv=c.WinDLL("advapi32")
    mpr=c.WinDLL("mpr")
    kernel=c.WinDLL("kernel32")
    server=share.split("\\")[2]
    token=w.HANDLE()
    # NEW_CREDENTIALS only creates an isolated outbound identity. Require actual
    # SMB access below. The configured home share MUST deny guest access.
    if not adv.LogonUserW(name,server,password,9,3,c.byref(token)):
        return False
    try:
        if not adv.ImpersonateLoggedOnUser(token):
            return False
        resource=Resource(type=1,remote=share)
        if mpr.WNetAddConnection2W(c.byref(resource),password,server+"\\"+name,4):
            return False
        identity=c.create_unicode_buffer(512)
        size=w.DWORD(len(identity))
        if mpr.WNetGetUserW(share,identity,c.byref(size)):
            return False
        if identity.value.split("\\")[-1].casefold()!=name.casefold():
            return False
        # Query the directory itself without enumerating any private files.
        kernel.CreateFileW.restype=w.HANDLE
        handle=kernel.CreateFileW(share,1,7,None,3,0x02000000,None)
        if handle in (None,w.HANDLE(-1).value):
            return False
        kernel.CloseHandle(w.HANDLE(handle))
        return True
    finally:
        adv.RevertToSelf()
        kernel.CloseHandle(token)


if __name__=="__main__":
    sys.exit(0 if check(*json.load(sys.stdin)) else 1)
