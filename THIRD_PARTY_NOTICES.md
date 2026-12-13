# Third-party notices

## nzlang/unlock.py

`nzlang/unlock.py` is a cleaned, English-only rework of `unlock.py` from
**nikon-z-region-unlock** (<https://github.com/PuzzleFF/nikon-z-region-unlock>),
which is itself an independent implementation of the method published in
**summershrimp/NikonUnlock** (<https://github.com/summershrimp/NikonUnlock>).

Changes in this copy: removed the bilingual (Chinese) strings, sorted imports,
replaced blind `except Exception` with specific `usb.core.USBError` handling and
stderr diagnostics, and added a write-counter line. Behaviour and the CLI are
otherwise unchanged.

## nzlang/wpd.py

The `WpdCamera` transport in `nzlang/wpd.py` is ported from `wpd_transport.py` in
**summershrimp/NikonUnlock** (<https://github.com/summershrimp/NikonUnlock>), which
is MIT-licensed. The high-level operations below it are this project's own. This lets
the tool drive the camera through Windows' native WPD/MTP driver (no WinUSB/Zadig).

Both upstream projects are MIT-licensed. The MIT notice is reproduced below.

```
MIT License

Copyright (c) the nikon-z-region-unlock (PuzzleFF) and NikonUnlock (summershrimp) authors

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
