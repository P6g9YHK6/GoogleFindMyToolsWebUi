# Accessibility

GoogleFindMyToolsWebUi should work for everyone, whether you see, hear, touch or type differently. The aim is [WCAG 2.2](https://www.w3.org/TR/WCAG22/) level AA, for the web UI and for the [website](https://p6g9yhk6.github.io/GoogleFindMyToolsWebUi/). Nobody has certified it; what's below is what the project tests itself.

## What works

- No problems found by axe-core on any page of the web UI or the website, in light and dark and at phone size. That's checked on every release and every change to how it looks, and fails the build
- Text has a contrast of at least 4.5:1 in both themes, chips and badges included
- A "Skip to content" link comes first on every page
- Every link, button and field can be reached with the keyboard, in a sensible order, with a visible focus ring; the wide Logs table can be scrolled with the keyboard
- Every control has a name for screen readers, including the buttons that only show an icon (Locate, Play sound), the fields of the forwarding editor and the pins on the map
- The map has a list of the same devices next to it, with a filter, so you don't need the map to find one
- Links inside text are underlined, not told apart by colour alone
- Light and dark themes, or the system's; the layout works from a phone screen up
- On the website, nothing moves if your system asks for reduced motion

## Known limits

- The map itself is a picture of tiles: use the device list beside it, which holds the same information
- Status chips (Fresh, Stale, Tracking off) use colour and a word together; the word is what counts
- Automated checks can't tell how it sounds. It hasn't been tested by someone who relies on a screen reader, so reports are very welcome

## Reporting a problem

[Open an issue](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/issues/new/choose) and say what you were trying to do, what got in the way, and which screen reader, keyboard or setting you use. The version (bottom of the sidebar) and the browser help too.
