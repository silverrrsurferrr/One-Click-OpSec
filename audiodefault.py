"""Read and set Windows' default microphone and speakers.

VB-CABLE makes itself the default device when it is installed; setup records the user's
defaults first and puts them back afterwards.
"""
import ctypes
from ctypes import POINTER, c_int, c_uint, c_void_p
from ctypes import wintypes as W

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

eRender, eCapture = 0, 1
ROLES = (0, 1, 2)         # console, multimedia, communications


class IMMDevice(IUnknown):
    _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
    _methods_ = [
        COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID)), (["in"], W.DWORD), (["in"], c_void_p), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "OpenPropertyStore", (["in"], W.DWORD), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "GetId", (["out"], POINTER(W.LPWSTR))),
        COMMETHOD([], HRESULT, "GetState", (["out"], POINTER(W.DWORD))),
    ]


class IMMDeviceEnumerator(IUnknown):
    _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _methods_ = [
        COMMETHOD([], HRESULT, "EnumAudioEndpoints", (["in"], c_int), (["in"], W.DWORD), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint", (["in"], c_int), (["in"], c_int), (["out"], POINTER(POINTER(IMMDevice)))),
    ]


class IPolicyConfig(IUnknown):
    _iid_ = GUID("{F8679F50-850A-41CF-9C72-430F290290C8}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetMixFormat", (["in"], W.LPCWSTR), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "GetDeviceFormat", (["in"], W.LPCWSTR), (["in"], c_int), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "ResetDeviceFormat", (["in"], W.LPCWSTR)),
        COMMETHOD([], HRESULT, "SetDeviceFormat", (["in"], W.LPCWSTR), (["in"], c_void_p), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetProcessingPeriod", (["in"], W.LPCWSTR), (["in"], c_int), (["out"], POINTER(ctypes.c_int64)), (["out"], POINTER(ctypes.c_int64))),
        COMMETHOD([], HRESULT, "SetProcessingPeriod", (["in"], W.LPCWSTR), (["in"], POINTER(ctypes.c_int64))),
        COMMETHOD([], HRESULT, "GetShareMode", (["in"], W.LPCWSTR), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "SetShareMode", (["in"], W.LPCWSTR), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "GetPropertyValue", (["in"], W.LPCWSTR), (["in"], c_void_p), (["out"], POINTER(c_void_p))),
        COMMETHOD([], HRESULT, "SetPropertyValue", (["in"], W.LPCWSTR), (["in"], c_void_p), (["in"], c_void_p)),
        COMMETHOD([], HRESULT, "SetDefaultEndpoint", (["in"], W.LPCWSTR), (["in"], c_uint)),
        COMMETHOD([], HRESULT, "SetEndpointVisibility", (["in"], W.LPCWSTR), (["in"], c_int)),
    ]


CLSID_MMDeviceEnumerator = GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
CLSID_PolicyConfig = GUID("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}")


def get_defaults():
    """{"capture": endpoint id, "render": endpoint id} (None where there's no device)."""
    comtypes.CoInitialize()
    en = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, interface=IMMDeviceEnumerator)
    out = {}
    for name, flow in (("render", eRender), ("capture", eCapture)):
        try:
            out[name] = en.GetDefaultAudioEndpoint(flow, 0).GetId()
        except comtypes.COMError:
            out[name] = None
    return out


def set_default(endpoint_id):
    comtypes.CoInitialize()
    pc = comtypes.CoCreateInstance(CLSID_PolicyConfig, interface=IPolicyConfig)
    for role in ROLES:
        pc.SetDefaultEndpoint(endpoint_id, role)


def restore(saved):
    """Put back defaults recorded by get_defaults(), if they changed."""
    now = get_defaults()
    for k in ("render", "capture"):
        if saved.get(k) and now.get(k) != saved[k]:
            try:
                set_default(saved[k])
            except Exception:
                pass


def endpoint_for_pnp(instance_id):
    """SWD\\MMDEVAPI\\{0.0.1.00000000}.{guid}  ->  {0.0.1.00000000}.{guid}"""
    return instance_id.split("\\")[-1] if instance_id else None
