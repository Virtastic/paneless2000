#!/usr/bin/python3 -I
"""Writes the Qt configuration: colour schemes and system-wide defaults for qt5ct and qt6ct (Windows 2000's own colours)."""
import os, sys
R = sys.argv[1]
ROLES = 'WindowText Button Light Midlight Dark Mid Text BrightText ButtonText Base Window Shadow Highlight HighlightedText Link LinkVisited AlternateBase NoRole ToolTipBase ToolTipText PlaceholderText Accent'.split()
A = dict(WindowText='000000', Button='d4d0c8', Light='ffffff', Midlight='d4d0c8', Dark='808080', Mid='8d8a85', Text='000000', BrightText='ffffff',
         ButtonText='000000', Base='ffffff', Window='d4d0c8', Shadow='404040', Highlight='0a246a', HighlightedText='ffffff', Link='0000ff',
         LinkVisited='800080', AlternateBase='ffffff', NoRole='000000', ToolTipBase='ffffe1', ToolTipText='000000', PlaceholderText='808080', Accent='0a246a')
I = dict(A, Highlight='d4d0c8', HighlightedText='000000')            # Windows shows an unfocused selection in the face colour
D = dict(A, WindowText='808080', Text='808080', ButtonText='808080', Base='d4d0c8', Highlight='808080', HighlightedText='d4d0c8', AlternateBase='d4d0c8')
def put(p, t):
    os.makedirs(os.path.dirname(R + p), exist_ok=True); open(R + p, 'w').write(t)
for q, n in (('qt5ct', 21), ('qt6ct', 22)):
    row = lambda d: ', '.join('#ff' + d[r] for r in ROLES[:n])
    put(f'/usr/share/{q}/colors/PANELESS.conf', f'[ColorScheme]\nactive_colors={row(A)}\ndisabled_colors={row(D)}\ninactive_colors={row(I)}\n')
    font = lambda f, s: f'"{f},{s},-1,5,50,0,0,0,0,0"' if q == 'qt5ct' else f'"{f},{s},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"'
    put(f'/etc/xdg/{q}/{q}.conf', f'''[Appearance]
color_scheme_path=/usr/share/{q}/colors/PANELESS.conf
custom_palette=true
icon_theme=Win2K
standard_dialogs=xdgdesktopportal
style=Windows

[Fonts]
fixed={font('DejaVu Sans Mono', 9)}
general={font('PANELESS Tahoma 11', 8.25)}

[Interface]
activate_item_on_single_click=0
buttonbox_layout=0
cursor_flash_time=1060
dialog_buttons_have_icons=0
double_click_interval=500
gui_effects=@Invalid()
keyboard_scheme=0
menus_have_icons=false
show_shortcuts_in_context_menus=true
stylesheets=@Invalid()
toolbutton_style=4
underline_shortcut=1
wheel_scroll_lines=3

[Troubleshooting]
force_raster_widgets=1
ignored_applications=@Invalid()
''')

# KDE programs take colours, fonts and icons from kdeglobals, not from qt6ct: the same values once more. In ~/.config (skel),
# because Flatpak programs may read that one file (xdg-config/kdeglobals) and nothing in /etc.
rgb = lambda h: ','.join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))
def colors(name, bg, fg='000000', alt=None, focus='0a246a'):
    f = {'BackgroundNormal': bg, 'BackgroundAlternate': alt or bg, 'DecorationFocus': focus, 'DecorationHover': focus, 'ForegroundNormal': fg,
         'ForegroundActive': fg, 'ForegroundInactive': '808080' if fg == '000000' else fg, 'ForegroundLink': '0000ff' if fg == '000000' else fg,
         'ForegroundVisited': '800080' if fg == '000000' else fg, 'ForegroundNegative': '800000' if fg == '000000' else fg,
         'ForegroundNeutral': '808000' if fg == '000000' else fg, 'ForegroundPositive': '008000' if fg == '000000' else fg}
    return f'[Colors:{name}]\n' + ''.join(f'{k}={rgb(v)}\n' for k, v in sorted(f.items())) + '\n'
KF = 'PANELESS Tahoma 11,8.25,-1,5,400,0,0,0,0,0,0,0,0,0,0,1'
G = ('[ColorEffects:Disabled]\nColorAmount=0\nColorEffect=0\nContrastAmount=0.55\nContrastEffect=1\nIntensityAmount=0\nIntensityEffect=0\n\n'
    '[ColorEffects:Inactive]\nChangeSelectionColor=true\nEnable=false\n\n'
    + colors('Button', 'd4d0c8') + colors('Complementary', 'd4d0c8') + colors('Header', 'd4d0c8') + colors('Selection', '0a246a', 'ffffff')
    + colors('Tooltip', 'ffffe1') + colors('View', 'ffffff') + colors('Window', 'd4d0c8')
    + f'[General]\nColorScheme=PANELESS\nfixed=DejaVu Sans Mono,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1\nfont={KF}\nmenuFont={KF}\nsmallestReadableFont={KF}\ntoolBarFont={KF}\n\n'
    '[Icons]\nTheme=Win2K\n\n[KDE]\nAnimationDurationFactor=0\nShowIconsInMenuItems=false\nShowIconsOnPushButtons=false\nSingleClick=false\nwidgetStyle=Windows\n\n'
    '[Toolbar style]\nToolButtonStyle=IconOnly\n\n'
    f'[WM]\nactiveBackground={rgb("0a246a")}\nactiveForeground=255,255,255\ninactiveBackground=128,128,128\ninactiveForeground={rgb("d4d0c8")}\n')
# without KDE's own platform plugin a KDE program picks a scheme by name (UiSettings), or it would use Breeze
put('/etc/skel/.config/kdeglobals', G + '\n[UiSettings]\nColorScheme=PANELESS\n')
put('/usr/share/color-schemes/PANELESS.colors', G.split('[Icons]')[0].replace('ColorScheme=PANELESS', 'ColorScheme=PANELESS\nName=PANELESS'))
