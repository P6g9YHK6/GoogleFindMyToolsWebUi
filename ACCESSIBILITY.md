# Accessibility

GoogleFindMyToolsWebUi should work for everyone, whether you see, hear, touch or type differently. The aim is [WCAG 2.2](https://www.w3.org/TR/WCAG22/) level AA, for the web UI and for the [website](https://p6g9yhk6.github.io/GoogleFindMyToolsWebUi/). It isn't there yet in the web UI; what's below is what the project tests itself, and nobody has certified it.

## What works

**On the website**

- No problems found by axe-core, in light and dark and at phone size. That's checked on every change and fails the build
- Everything can be reached with the keyboard, starting with a "Skip to content" link, and you can see where you are
- Every picture has a text alternative
- It follows the system's light or dark setting, and nothing moves if your system asks for reduced motion

**In the web UI**

- Every link and button can be reached with the keyboard, in a sensible order, with a visible focus ring
- Buttons that only show an icon, like Locate and Play sound, have a name
- Light and dark themes, or the system's
- The layout works from a phone screen up
- The map has a list of the same devices next to it, with a filter, so you don't need the map to find one

## Known limits

The web UI is checked with axe-core on every change too, but these are still open, so they don't fail the build yet:

- Contrast: several small labels and chips are under 4.5:1, mostly in the dark theme (Forwarding Settings, Config and Logs are the worst)
- Some form fields have no name for screen readers: the endpoint URL field, the header rows, the Body type list, and the two filters on Logs
- The pins on the map can be clicked but have no name; use the list next to the map instead
- There is no "Skip to content" link yet, so the sidebar comes first on every page
- On a phone, the wide Logs table scrolls sideways but can't be scrolled with the keyboard
- A few tables have an empty header, and one link on Firmware is only told apart by its colour

It hasn't been tested by someone who relies on a screen reader, so reports are very welcome.

## Reporting a problem

[Open an issue](https://github.com/P6g9YHK6/GoogleFindMyToolsWebUi/issues/new/choose) and say what you were trying to do, what got in the way, and which screen reader, keyboard or setting you use. The version (bottom of the sidebar) and the browser help too.
