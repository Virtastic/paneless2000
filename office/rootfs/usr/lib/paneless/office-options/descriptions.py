"""What the Description button of Tools > Customize > Commands and the Description field of Customize Keyboard say.  Our own words; a command that is not
here gets Windows' "No Help topic is associated with this item."."""
_TEXT = '''
AddDirect|Creates a new, blank file based on the default template.
NewDoc|Creates a new file.
Open OpenFromWriter OpenFromCalc OpenFromImpress|Opens or finds a file.
CloseDoc|Closes the active file.
Save|Saves the active file with its current name, location and format.
SaveAs|Saves the active file with a different name, location or format.
SaveAll|Saves all open files.
Print|Prints the active file and lets you choose the printer and the pages.
PrintDefault|Prints the active file with the current print settings.
PrintPreview|Shows how the file will look when it is printed.
PageDialog PageFormatDialog PageSetup|Sets margins, paper size, orientation and other layout options for the active file.
SendMail|Sends the file as an attachment of an e-mail message.
SetDocumentProperties|Displays the property sheet for the active file.
VersionDialog|Saves and manages several versions of a document in one file.
Quit|Closes this program after prompting you to save any unsaved files.
Undo|Reverses the last command or deletes the last entry you typed.
Redo|Reverses the action of the Undo command.
Repeat|Repeats your last command or action.
Cut|Removes the selection from the active document and places it on the Clipboard.
Copy|Copies the selection to the Clipboard.
Paste|Inserts the contents of the Clipboard at the insertion point and replaces any selection.
PasteSpecial|Pastes, links or embeds the contents of the Clipboard in the format you choose.
Delete ClearContents|Deletes the selection without putting it on the Clipboard.
SelectAll|Selects everything in the active window.
SearchDialog|Searches for text, formatting or special marks, and can replace what is found.
GoToPage GotoPage JumpToTable|Moves to the place you name.
FormatPaintbrush|Copies the format from the selection and applies it to the text or object you click.
Bold|Makes the selected text and numbers bold. If the selection is already bold, removes the bold formatting.
Italic|Makes the selected text and numbers italic. If the selection is already italic, removes the italic formatting.
Underline|Underlines the selected text and numbers. If the selection is already underlined, removes the underlining.
Strikeout|Draws a line through the selected text.
SuperScript|Raises the selected text above the baseline and makes it smaller.
SubScript|Lowers the selected text below the baseline and makes it smaller.
CharFontName|Changes the font of the selected text and numbers.
FontHeight|Changes the size of the selected text and numbers.
Grow|Increases the font size of the selected text.
Shrink|Decreases the font size of the selected text.
FontDialog|Changes the font and character spacing of the selected text.
Color FontColor|Formats the selected text with the color you click.
CharBackColor|Marks text so that it stands out from the text around it.
ParagraphDialog|Changes paragraph indents, text alignment, line spacing and other paragraph formats.
LeftPara CommonAlignLeft AlignLeft|Aligns the selection to the left with a ragged right margin.
CenterPara CommonAlignHorizontalCenter AlignHorizontalCenter|Centers the selection.
RightPara CommonAlignRight AlignRight|Aligns the selection to the right with a ragged left margin.
JustifyPara CommonAlignJustified AlignBlock|Aligns the selection to both the left and the right margin.
DefaultNumbering|Adds numbers to or removes numbers from the selected paragraphs.
DefaultBullet|Adds bullets to or removes bullets from the selected paragraphs.
BulletsAndNumberingDialog OutlineBullet|Adds bullets or numbers to paragraphs and changes how they look.
DecrementIndent DecrementLevel OutlineLeft|Moves the paragraph one level to the left.
IncrementIndent IncrementLevel OutlineRight|Moves the paragraph one level to the right.
StyleApply|Applies a style to the selection.
DesignerDialog SidebarDeck.StyleListDeck|Defines or applies a style to the selection.
FormatColumns|Changes the number of columns in a document or section.
ChangeCaseToUpper|Changes the selected text to capital letters.
ChangeCaseToLower|Changes the selected text to small letters.
InsertTable|Inserts a table with the number of columns and rows you choose.
TableDialog|Changes the size, alignment and borders of the table.
MergeCells|Combines the selected cells into one cell.
SplitCell|Divides a cell into several cells.
DeleteRows|Deletes the selected rows.
DeleteColumns|Deletes the selected columns.
DeleteTable|Deletes the table.
EntireRow SelectRow|Selects the entire row.
EntireColumn SelectColumn|Selects the entire column.
TableSort SortDialog DataSort|Arranges the selected rows or lists alphabetically, by number or by date.
HeadingRowsRepeat|Uses the selected rows as the heading of the table on every page.
ConvertTextToTable|Turns the selected text into a table.
ConvertTableToText|Turns the table into regular text.
SetBorderStyle|Adds or removes a border around the selection.
FrameLineColor XLineColor|Adds, changes or removes the line color.
XLineStyle LineWidth|Changes the style and thickness of the line.
FillColor BackgroundColor|Adds, changes or removes the fill color.
InsertPagebreak InsertBreak|Inserts a page break in front of the insertion point.
InsertPageNumbersField|Inserts a page number that changes by itself when pages are added or deleted.
InsertDateTime InsertDateField InsertDateFieldVar|Adds the date or the time.
InsertFieldCtrl InsertField|Inserts a field at the insertion point.
InsertSymbol InsertSymbolDialog|Inserts symbols and special characters from the fonts on your computer.
InsertAnnotation|Inserts a comment at the insertion point.
InsertFootnoteDialog InsertFootnote|Inserts a footnote or endnote at the insertion point.
InsertBookmark|Creates bookmarks that mark selected text or items.
InsertGraphic|Inserts a picture from a file.
InsertObject|Inserts an object such as a chart, drawing or equation at the insertion point.
InsertObjectChart|Starts the Chart Wizard, which creates a chart.
InsertDoc|Inserts all or part of a file at the insertion point.
HyperlinkDialog|Inserts a new hyperlink or edits the selected one.
RemoveHyperlink|Removes the hyperlink from the selection.
SourceView|Shows the HTML source of the page.
SpellingAndGrammarDialog SpellDialog|Checks the active file for possible spelling errors.
ThesaurusDialog|Replaces a word with a synonym or related word.
HyphenateDialog Hyphenate|Hyphenates words at the ends of lines.
WordCountDialog|Counts the pages, words, characters, paragraphs and lines of the document.
AutoCorrectDlg|Sets options that correct text automatically as you type.
TrackChanges|Marks changes in the document and keeps track of them.
MacroDialog RunMacro|Runs, edits, creates or deletes a macro.
MacroRecorder|Records a series of actions as a macro.
MailMergeWizard MergeDialog|Produces letters, labels, envelopes and other merged documents.
Zoom|Enlarges or reduces the display of the active document.
FullScreen|Hides most screen elements so that you can see more of the document.
Ruler ShowRuler|Displays or hides the ruler.
StatusBarVisible|Shows or hides the status bar.
InputLineVisible|Displays or hides the formula bar.
ControlCodes|Displays or hides nonprinting characters such as tab characters, paragraph marks and hidden text.
NormalView NormalViewMode PrintLayout|Switches to normal view.
PagebreakMode PageBreakPreview|Switches to page break preview.
OutlineMode|Switches to outline view.
SlideMasterPage|Displays the slide master.
DiaMode|Displays small versions of all slides.
NotesMode|Displays the notes page of the slide.
Presentation PresentationCurrentSlide|Runs your slide show.
PresentationDialog|Sets options for running your slide show.
RehearseTimings|Runs your slide show in rehearsal mode, in which you can set the time of each slide.
CustomAnimation|Adds or changes animation effects of the current slide.
SlideChangeWindow|Adds or changes the effect that introduces a slide during a slide show.
InsertPage|Inserts a new slide after the active slide.
DuplicatePage|Inserts a copy of the current slide after it.
DeletePage|Deletes the current slide.
AutoSum|Adds numbers automatically with the SUM function.
FunctionDialog|Lists the functions and their formats and lets you set their arguments.
SortAscending|Sorts the selected items from the beginning of the alphabet, the lowest number or the earliest date.
SortDescending|Sorts the selected items from the end of the alphabet, the highest number or the latest date.
DataFilterAutoFilter|Selects items from a list by means of arrows in its headings.
DataFilterSpecialFilter|Filters a list by the conditions you write in cells.
DataSubTotals|Calculates subtotal and grand total values for a list.
Validation|Defines what data may be entered into the selected cells.
DataConsolidate|Summarizes the data of one or more ranges.
DataDataPilotRun DataPilotRun|Creates a table that summarizes a list.
GoalSeekDialog|Finds the value for one cell that gives another cell the result you want.
ScenarioManager|Creates and saves different sets of values for a sheet.
FormatCellDialog|Applies formats to the selected cells.
NumberFormatCurrency|Applies the currency style to the selected cells.
NumberFormatPercent|Applies the percent style to the selected cells.
NumberFormatIncDecimals|Shows more digits after the decimal point.
NumberFormatDecDecimals|Shows fewer digits after the decimal point.
ToggleMergeCells|Combines the selected cells into one and centers the entry.
RowHeight|Changes the height of the selected rows.
ColumnWidth|Changes the width of the selected columns.
InsertRowsBefore InsertRows|Inserts rows above the selection.
InsertColumnsBefore InsertColumns|Inserts columns to the left of the selection.
Insert|Inserts a new worksheet.
Remove|Deletes the selected sheets.
RenameTable|Gives the active sheet another name.
FreezePanes|Freezes the panes above and to the left of the active cell.
SplitWindow|Splits the active window into panes.
AddWatch|Watches a value.
Protect|Prevents changes to the active sheet.
ToolProtectionDocument|Prevents changes to the structure of the workbook.
NewWindow|Opens a new window with the same contents as the active window.
CloseWin|Closes the active window.
HelpIndex|Opens Help.
About|Displays the version number of this program.
OptionsTreeDialog|Changes settings of this program such as screen appearance, printing, editing and spelling.
InsertDraw|Displays or hides the Drawing toolbar.
SelectObject|Changes the pointer to an arrow that selects objects.
Line|Draws a straight line where you drag.
LineArrowEnd|Draws a line with an arrowhead where you drag.
Rect|Draws a rectangle where you drag.
Ellipse|Draws an oval where you drag.
Text DrawText|Draws a text box where you drag.
FontworkGalleryFloater|Creates text effects by inserting a drawing object.
FormatGroup|Groups the selected objects so that you can move or format them as one object.
FormatUngroup|Ungroups the selected group of objects.
BringToFront|Places the selected object in front of all others.
SendToBack|Places the selected object behind all others.
ObjectForwardOne Forward|Brings the selected object one step closer to the front.
ObjectBackOne Backward|Sends the selected object one step toward the back.
FlipHorizontal MirrorHorz|Flips the selected object from left to right.
FlipVertical MirrorVert|Flips the selected object from top to bottom.
ToggleObjectRotateMode|Turns the selected object freely.
FillShadow|Adds a shadow to the selected object.
ExtrusionToggle|Applies a 3-D effect to the selected object.
'''
DESCRIPTIONS = {'.uno:' + c: t for names, _, t in (line.partition('|') for line in _TEXT.strip().splitlines()) for c in names.split()}
DESCRIPTIONS.update({'paneless.office:NewDialog': 'Creates a new file.', 'paneless.office:New': 'Creates a new, blank file based on the default template.',
                     'paneless.office:Options': DESCRIPTIONS['.uno:OptionsTreeDialog'],
                     'paneless.office:Customize': 'Customizes toolbar buttons, menu commands and shortcut key assignments.'})

# "What's This?" of the Customize windows, our own words: the text of the control, or of the label in front of a field or list
WHATS = {
    'Toolbars:': 'Lists the toolbars. A toolbar with a check mark is on the screen; click the check box to show or hide it.',
    'New...': 'Makes a new, empty toolbar. Then drag commands to it from the Commands tab.',
    'Rename...': 'Gives a toolbar that you made another name.',
    'Delete': 'Deletes a toolbar that you made. The built-in toolbars cannot be deleted; use Reset to undo their changes.',
    'Reset...': 'Removes every change you made to the selected built-in toolbar or to the menu bar.',
    'Attach...': 'Not available: a workbook cannot carry toolbars.',
    'Categories:': 'Lists the groups of commands. Click one to see its commands in the Commands box.',
    'Commands:': 'Lists the commands of the selected category. Drag a command to a toolbar or to a menu, or double-click it.',
    'Selected command:': 'What the buttons below work on.',
    'Description': 'Tells what the selected command does.',
    'Modify Selection': 'Changes the button you clicked on a toolbar: its name, picture, style and group.',
    'Save in:': 'Your toolbars and menus are kept in Normal.dot and are there in every document.',
    'Save changes in:': 'Your shortcut keys are kept in Normal.dot and work in every document.',
    'Standard and Formatting toolbars share one row': 'Shows the two toolbars beside each other. Clear the check box to give each a row of its own.',
    'Menus show recently used commands first': 'Not available: the menus always show all their commands.',
    'Show full menus after a short delay': 'Not available: the menus always show all their commands.',
    'Reset my usage data': 'Not available: the menus always show all their commands.',
    'Large icons': 'Shows larger pictures on the toolbars.',
    'List font names in their font': 'Shows each name in the Font box in its own font.',
    'Show ScreenTips on toolbars': 'Shows the name of a button when you rest the pointer on it.',
    'Show shortcut keys in ScreenTips': 'Adds the shortcut key to the name.',
    'Menu animations:': 'Selects how the menus open.',
    'Toolbar name:': 'Type a name for the toolbar.',
    'Make toolbar available to:': 'Your toolbars are kept in Normal.dot and are there in every document.',
    'Press new shortcut key:': 'Press the keys you want for the selected command. What they do now is shown below.',
    'Current keys:': 'Lists the shortcut keys of the selected command.',
    'Assign': 'Gives the keys you pressed to the selected command.',
    'Remove': 'Takes the selected keys away from the command.',
    'Reset All...': 'Puts back every shortcut key you changed.',
    'OK': 'Closes the window and keeps the changes.',
    'Cancel': 'Closes the window without keeping the changes.',
    'Close': 'Closes the window. Your changes are made already.',
    'Help': 'Tells what you can do on this tab.',
    'Keyboard...': 'Opens the window in which you give commands shortcut keys.',
    'Clear': 'Erases the whole picture.',
    'Erase:': 'Click here, then click the points of the picture that you want to erase.',
    'Colors': 'Click a color, then click the points of the picture that you want to paint.',
    'Move': 'Moves the picture by one point.',
    'Preview': 'Shows the picture as it will be on the toolbar.',
    'Picture': 'Click or drag to paint with the selected color.',
}
