"""Device lists: webcams (DirectShow order = OpenCV index), microphones and outputs (WASAPI),
and the Windows device instance IDs the kill switch disables."""
import ctypes
from ctypes import HRESULT, POINTER, byref, c_long, c_ulong, c_void_p
from ctypes import wintypes as W

import comtypes
from comtypes import COMMETHOD, GUID, IUnknown
from comtypes.automation import VARIANT

CLSID_SystemDeviceEnum = GUID("{62BE5D10-60EB-11d0-BD3B-00A0C911CE86}")
CLSID_VideoInputDeviceCategory = GUID("{860BB310-5D01-11d0-BD3B-00A0C911CE86}")


class IErrorLog(IUnknown):
    _iid_ = GUID("{3127CA40-446E-11CE-8135-00AA004BB851}")


class IPropertyBag(IUnknown):
    _iid_ = GUID("{55272A00-42CB-11CE-8135-00AA004BB851}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Read", (["in"], W.LPCOLESTR, "name"), (["in"], POINTER(VARIANT), "var"),
                  (["in"], POINTER(IErrorLog), "log")),
        COMMETHOD([], HRESULT, "Write", (["in"], W.LPCOLESTR, "name"), (["in"], POINTER(VARIANT), "var")),
    ]


class IMoniker(IUnknown):
    _iid_ = GUID("{0000000f-0000-0000-C000-000000000046}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetClassID", (["out"], POINTER(GUID), "clsid")),
        COMMETHOD([], HRESULT, "IsDirty"),
        COMMETHOD([], HRESULT, "Load", (["in"], c_void_p, "stm")),
        COMMETHOD([], HRESULT, "Save", (["in"], c_void_p, "stm"), (["in"], W.BOOL, "clear")),
        COMMETHOD([], HRESULT, "GetSizeMax", (["out"], POINTER(ctypes.c_ulonglong), "size")),
        COMMETHOD([], HRESULT, "BindToObject", (["in"], c_void_p, "bc"), (["in"], c_void_p, "mkToLeft"),
                  (["in"], POINTER(GUID), "riid"), (["out"], POINTER(c_void_p), "obj")),
        COMMETHOD([], HRESULT, "BindToStorage", (["in"], c_void_p, "bc"), (["in"], c_void_p, "mkToLeft"),
                  (["in"], POINTER(GUID), "riid"), (["out"], POINTER(c_void_p), "obj")),
    ]


class IEnumMoniker(IUnknown):
    _iid_ = GUID("{00000102-0000-0000-C000-000000000046}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Next", (["in"], c_ulong, "celt"), (["out"], POINTER(POINTER(IMoniker)), "rgelt"),
                  (["out"], POINTER(c_ulong), "fetched")),
        COMMETHOD([], HRESULT, "Skip", (["in"], c_ulong, "celt")),
        COMMETHOD([], HRESULT, "Reset"),
    ]


class ICreateDevEnum(IUnknown):
    _iid_ = GUID("{29840822-5B84-11D0-BD3B-00A0C911CE86}")
    _methods_ = [
        COMMETHOD([], HRESULT, "CreateClassEnumerator", (["in"], POINTER(GUID), "clsid"),
                  (["out"], POINTER(POINTER(IEnumMoniker)), "enum"), (["in"], W.DWORD, "flags")),
    ]


def _range_methods():
    return [
        COMMETHOD([], HRESULT, "GetRange", (["in"], c_long, "prop"), (["out"], POINTER(c_long), "min"),
                  (["out"], POINTER(c_long), "max"), (["out"], POINTER(c_long), "step"),
                  (["out"], POINTER(c_long), "default"), (["out"], POINTER(c_long), "caps")),
        COMMETHOD([], HRESULT, "Set", (["in"], c_long, "prop"), (["in"], c_long, "value"), (["in"], c_long, "flags")),
        COMMETHOD([], HRESULT, "Get", (["in"], c_long, "prop"), (["out"], POINTER(c_long), "value"),
                  (["out"], POINTER(c_long), "flags")),
    ]


class IAMVideoProcAmp(IUnknown):
    _iid_ = GUID("{C6E13360-30AC-11d0-A18C-00A0C9118956}")
    _methods_ = _range_methods()


class IAMCameraControl(IUnknown):
    _iid_ = GUID("{C6E13370-30AC-11d0-A18C-00A0C9118956}")
    _methods_ = _range_methods()


class IBaseFilter(IUnknown):
    _iid_ = GUID("{56a86895-0ad4-11ce-b03a-0020af0ba770}")


class ISpecifyPropertyPages(IUnknown):
    _iid_ = GUID("{B196B28B-BAB4-101A-B69C-00AA00341D07}")
    _methods_ = [COMMETHOD([], HRESULT, "GetPages", (["out"], ctypes.c_byte * 16, "pages"))]


AUTO, MANUAL = 1, 2

# key: (interface, property id, label, group, unit hint)
CONTROLS = {
    "brightness":    ("amp", 0, "Brightness", "image"),
    "contrast":      ("amp", 1, "Contrast", "image"),
    "saturation":    ("amp", 3, "Saturation", "color"),
    "hue":           ("amp", 2, "Hue", "color"),
    "sharpness":     ("amp", 4, "Sharpness", "image"),
    "gamma":         ("amp", 5, "Gamma", "image"),
    "white_balance": ("amp", 7, "White balance", "color"),
    "backlight":     ("amp", 8, "Backlight compensation", "light"),
    "gain":          ("amp", 9, "Gain", "light"),
    "powerline":     ("amp", 13, "Anti-flicker", "light"),
    "exposure":      ("cam", 4, "Exposure", "light"),
    "low_light":     ("cam", 19, "Low-light priority", "light"),
    "zoom":          ("cam", 3, "Zoom", "frame"),
    "pan":           ("cam", 0, "Pan", "frame"),
    "tilt":          ("cam", 1, "Tilt", "frame"),
    "roll":          ("cam", 2, "Roll", "frame"),
    "focus":         ("cam", 6, "Focus", "frame"),
    "iris":          ("cam", 5, "Iris", "light"),
}


def _bag_str(bag, name):
    v = VARIANT()
    try:
        bag.Read(name, byref(v), None)
        return v.value or ''
    except comtypes.COMError:
        return ""


def list_devices():
    """[(friendly name, device path, moniker)] for every video input device."""
    out = []
    dev_enum = comtypes.CoCreateInstance(CLSID_SystemDeviceEnum, interface=ICreateDevEnum)
    try:
        en = dev_enum.CreateClassEnumerator(byref(CLSID_VideoInputDeviceCategory), 0)
    except comtypes.COMError:
        return out
    if not en:
        return out
    while True:
        try:
            mon, fetched = en.Next(1)
        except comtypes.COMError:
            break
        if not fetched:
            break
        p = mon.BindToStorage(None, None, byref(IPropertyBag._iid_))
        bag = ctypes.cast(p, POINTER(IPropertyBag))
        name, path = _bag_str(bag, "FriendlyName"), _bag_str(bag, "DevicePath")
        out.append((name, path, mon))
    return out


def is_virtual(name, path=""):
    """Software cameras (ours, OBS's, AC310 Studio's, ...): never offered as the real webcam."""
    n, p = (name or "").lower(), (path or "").lower()
    return ("opsec" in n or "studio camera" in n or "virtual" in n or "obs" in n.split() or "vcamdevapi" in p
            or p.startswith("\\\\?\\swd#") or "{a3fce0f5-3493-419f-958a-aba1250ec20b}" in p)


def cameras():
    """[(index, name, path)] of real webcams; index is the OpenCV DirectShow index."""
    comtypes.CoInitialize()
    try:
        return [(i, n, p) for i, (n, p, _m) in enumerate(list_devices()) if not is_virtual(n, p)]
    except Exception:
        return []


def _wasapi(sd):
    for i, h in enumerate(sd.query_hostapis()):
        if "WASAPI" in h["name"]:
            return i
    return None


def microphones():
    """[name] of real microphones (WASAPI endpoint names), Windows default first."""
    import sounddevice as sd
    api = _wasapi(sd)
    out, default = [], None
    try:
        default = sd.query_hostapis(api)["default_input_device"] if api is not None else None
    except Exception:
        pass
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] == api and d["max_input_channels"] > 0 and "cable" not in d["name"].lower():
            (out.insert(0, d["name"]) if i == default else out.append(d["name"]))
    return out


def find_audio(name, output=False):
    """WASAPI device index by exact name, or substring."""
    import sounddevice as sd
    api = _wasapi(sd)
    key = "max_output_channels" if output else "max_input_channels"
    devs = [(i, d) for i, d in enumerate(sd.query_devices()) if d["hostapi"] == api and d[key] > 0]
    for i, d in devs:
        if d["name"] == name:
            return i
    for i, d in devs:
        if name.lower() in d["name"].lower():
            return i
    return None


def default_mic():
    import sounddevice as sd
    api = _wasapi(sd)
    try:
        i = sd.query_hostapis(api)["default_input_device"]
        return sd.query_devices(i)["name"] if i is not None and i >= 0 else ""
    except Exception:
        return ""


CABLE_PLAY = "CABLE Input"       # what OpSec plays into
CABLE_REC = "CABLE Output"       # what Discord records from


def cable_present():
    try:
        return find_audio(CABLE_PLAY, output=True) is not None
    except Exception:
        return False


def pnp_ids(camera_name, mic_name):
    """Windows instance IDs of the real webcam and microphone, for the kill switch."""
    import json
    import subprocess
    ps = ("$c=@(Get-PnpDevice -Class Camera,Image -PresentOnly -EA SilentlyContinue | "
          "Select FriendlyName,InstanceId); $m=@(Get-PnpDevice -Class AudioEndpoint -PresentOnly -EA SilentlyContinue | "
          "Select FriendlyName,InstanceId); @{c=$c;m=$m} | ConvertTo-Json -Depth 3 -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           timeout=30, creationflags=0x08000000)
        data = json.loads(r.stdout or "{}")
    except Exception:
        return None, None
    def pick(items, name):
        items = items if isinstance(items, list) else [items] if items else []
        for it in items:
            if it and it.get("FriendlyName") == name:
                return it.get("InstanceId")
        for it in items:
            if it and name and name.lower() in (it.get("FriendlyName") or "").lower():
                return it.get("InstanceId")
        return None
    return pick(data.get("c"), camera_name), pick(data.get("m"), mic_name)
