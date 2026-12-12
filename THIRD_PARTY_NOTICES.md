# Third-party notices

## app/unlock.py

`app/unlock.py` is a cleaned, English-only rework of `unlock.py` from
**nikon-z-region-unlock** (<https://github.com/PuzzleFF/nikon-z-region-unlock>),
which is itself an independent implementation of the method published in
**summershrimp/NikonUnlock** (<https://github.com/summershrimp/NikonUnlock>).

Changes in this copy: removed the bilingual (Chinese) strings, sorted imports,
replaced blind `except Exception` with specific `usb.core.USBError` handling and
stderr diagnostics, and added a write-counter line. Behaviour and the CLI are
otherwise unchanged.

The original is MIT-licensed. Its notice is reproduced below.

```
MIT License

Copyright (c) 2026 nikon-z-region-unlock contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
