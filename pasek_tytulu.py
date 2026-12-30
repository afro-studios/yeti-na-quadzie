"""
YETI NA QUADZIE - pasek tytułu okna w kolorze systemu

Na Windows domyślnie pasek tytułu jest zawsze biały.
dopasuj() prosi system o dopasowanie paska do ustawienia systemowego
Windows: Personalizacja > Kolory > tryb aplikacji. Poza Windows obecnie nic nie robi.
"""
import sys

if sys.platform == "win32":
    import ctypes
    import winreg
    from ctypes import wintypes

    import pygame

    _ustaw_atrybut_dwm = ctypes.WinDLL("dwmapi").DwmSetWindowAttribute
    _ustaw_atrybut_dwm.argtypes = [
        wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD
    ]
    _ustaw_atrybut_dwm.restype = ctypes.c_long

    def _czy_system_ma_ciemny_motyw():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", 0, winreg.KEY_READ) as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        except OSError:  # brak wpisu lub błąd = motyw jasny
            return False

    def dopasuj():
        """Ustawia kolor paska tytułu. Wołać po utworzeniu okna i po powrocie do niego (motyw mógł się zmienić w międzyczasie)."""
        try:
            uchwyt_okna = pygame.display.get_wm_info()["window"]
            czy_ciemny = wintypes.BOOL(_czy_system_ma_ciemny_motyw())
            # 20 = DWMWA_USE_IMMERSIVE_DARK_MODE
            _ustaw_atrybut_dwm(
                uchwyt_okna,
                20,
                ctypes.byref(czy_ciemny),
                ctypes.sizeof(czy_ciemny)
            )
        except Exception:  # gra powinna działać dalej
            pass
else:
    def dopasuj():
        """Poza Windowsem pasek tytułu pozostaje domyślny."""
