# PANELESS (futureapps): Windows 2000 look for Tk. Loaded by Tk itself through the X resource *TkTheme (Xresources/paneless-futureapps).
# Only defaults are set: a program that picks its own theme or colours keeps them.
package provide ttk::theme::paneless 1.0
namespace eval ttk::theme::paneless {
    variable s 1
    catch { if {$::env(QT_SCALE_FACTOR) >= 2} { set s 2 } }        ;# 91paneless-hidpi exports it at 200 %
    if {$s == 2} { tk scaling [expr {2 * 96 / 72.0}] }
    # Tahoma 8 = 11 px
    foreach f {TkDefaultFont TkTextFont TkMenuFont TkHeadingFont TkTooltipFont TkIconFont TkSmallCaptionFont TkCaptionFont} {
        catch { font configure $f -family Tahoma -size [expr {-11 * $s}] -weight normal }
    }
    catch { font configure TkCaptionFont -weight bold }
    catch { font configure TkFixedFont -size [expr {-13 * $s}] }
    # classic widgets
    foreach {o v} {
        background #d4d0c8 foreground #000000 activeBackground #d4d0c8 activeForeground #000000 disabledForeground #808080
        highlightBackground #d4d0c8 highlightThickness 0 troughColor #eae8e3 selectBackground #0a246a selectForeground #ffffff
        insertBackground #000000 selectBorderWidth 0
        Menu.activeBackground #0a246a Menu.activeForeground #ffffff Menu.activeBorderWidth 0 Menu.selectColor #000000
        Checkbutton.selectColor #ffffff Radiobutton.selectColor #ffffff
        Entry.background #ffffff Spinbox.background #ffffff Listbox.background #ffffff Text.background #ffffff Canvas.background #d4d0c8
    } { option add *$o $v widgetDefault }
    catch { . configure -background #d4d0c8 }

    ttk::style theme create paneless -parent alt -settings {
        ttk::style configure . -background #d4d0c8 -foreground #000000 -troughcolor #eae8e3 -bordercolor #404040 \
            -darkcolor #808080 -lightcolor #ffffff -selectbackground #0a246a -selectforeground #ffffff -insertcolor #000000 -font TkDefaultFont
        ttk::style map . -background {disabled #d4d0c8 active #d4d0c8} -foreground {disabled #808080}
        ttk::style map . -embossed {disabled 1}
        ttk::style configure TButton -anchor center -width -11 -padding {4 1} -relief raised -shiftrelief 1 \
            -highlightthickness 1 -highlightcolor #d4d0c8
        ttk::style map TButton -relief {{pressed !disabled} sunken {active !disabled} raised} -highlightcolor {alternate #000000}
        foreach w {TCheckbutton TRadiobutton} {
            ttk::style configure $w -indicatorcolor #ffffff -padding 2
            ttk::style map $w -indicatorcolor {pressed #d4d0c8 disabled #d4d0c8}
        }
        ttk::style configure TMenubutton -width -11 -padding {3 3} -relief raised
        ttk::style configure TEntry -padding 1
        ttk::style map TEntry -fieldbackground {readonly #d4d0c8 disabled #d4d0c8}
        ttk::style configure TCombobox -padding 1
        ttk::style map TCombobox -fieldbackground {readonly #ffffff disabled #d4d0c8} -foreground {{readonly focus} #ffffff} \
            -selectbackground {{readonly !focus} #ffffff} -selectforeground {{readonly !focus} #000000} -arrowcolor {disabled #808080}
        ttk::style configure ComboboxPopdownFrame -relief solid -borderwidth 1
        ttk::style configure TSpinbox -arrowsize 10 -padding {2 0 10 0}
        ttk::style map TSpinbox -fieldbackground {readonly #d4d0c8 disabled #d4d0c8} -arrowcolor {disabled #808080}
        ttk::style configure Toolbutton -relief flat -padding 2
        ttk::style map Toolbutton -relief {disabled flat selected sunken pressed sunken active raised}
        ttk::style configure TScrollbar -relief raised
        ttk::style configure TLabelframe -relief groove -borderwidth 2
        ttk::style configure TNotebook -tabmargins {2 2 1 0}
        ttk::style configure TNotebook.Tab -background #d4d0c8 -padding {6 2}
        ttk::style map TNotebook.Tab -background {selected #d4d0c8} -expand {selected {2 2 1 0}}
        ttk::style configure Heading -font TkHeadingFont -relief raised
        ttk::style configure Treeview -background #ffffff -fieldbackground #ffffff
        ttk::style map Treeview -background {disabled #d4d0c8 selected #0a246a} -foreground {disabled #808080 selected #ffffff}
        ttk::style configure TScale -groovewidth 4 -troughrelief sunken -borderwidth 2
        ttk::style configure TProgressbar -background #0a246a -borderwidth 0
    }
}
