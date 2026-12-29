#!/usr/bin/env python
"""Fill the gaps in the Toradex CE7 SDK that stop Qt 5.1.0 from compiling.

Run once on the build box (Python 2.7 or 3), before building Qt:
    C:\\Python27\\python.exe fix-ce-sdk.py [SDK dir] [WINCE700 dir]

The headers are Microsoft's, so they are not in this repo; this script inserts our
additions into the installed copies. Running it again changes nothing.
"""
from __future__ import print_function
import os
import shutil
import sys

SDK = r"C:\sensus\toradexsdk\Toradex_CE700"
WINCE = r"C:\WINCE700"

# header: [(text to insert before, addition)]
EDITS = {
    # The CRT declares the math functions globally but not as std::.
    "cmath": [("#endif /* _CMATH_ */", """
/* WEC7: the reduced CRT declares the math functions in the global
   namespace (stdlib.h) but does not expose them as std::. Bring them into
   std so std::floor, std::sqrt, etc. resolve (same entities -> corelibc). */
namespace std {
    using ::acos; using ::asin; using ::atan; using ::atan2;
    using ::cos;  using ::cosh; using ::exp;  using ::fabs; using ::fmod;
    using ::log;  using ::log10; using ::pow; using ::sin;  using ::sinh;
    using ::sqrt; using ::tan;  using ::tanh; using ::ceil; using ::floor;
}

""")],
    # Only the double versions exist; Qt calls the float ones.
    "math.h": [("#endif // _MATH_H_", """/* WEC7: the CE CRT exposes only the double-precision math functions, but Qt
   (qmath.h, QtGui math3d) calls the float variants. Provide thin wrappers.
   Guarded to C++; C translation units here do not use them. */
#ifdef __cplusplus
inline float sinf(float _X)   { return (float)sin((double)_X); }
inline float cosf(float _X)   { return (float)cos((double)_X); }
inline float tanf(float _X)   { return (float)tan((double)_X); }
inline float asinf(float _X)  { return (float)asin((double)_X); }
inline float acosf(float _X)  { return (float)acos((double)_X); }
inline float atanf(float _X)  { return (float)atan((double)_X); }
inline float atan2f(float _Y, float _X) { return (float)atan2((double)_Y, (double)_X); }
inline float logf(float _X)   { return (float)log((double)_X); }
inline float log10f(float _X) { return (float)log10((double)_X); }
inline float expf(float _X)   { return (float)exp((double)_X); }
inline float powf(float _B, float _E) { return (float)pow((double)_B, (double)_E); }
#endif /* __cplusplus */


""")],
    # Iterator traits for iterators that are neither pointers nor std::iterator.
    "iterator": [("\n_STD_END\n", """// WEC7: Qt container iterators (e.g. QList<T>::iterator) are neither raw
// pointers nor derived from std::iterator, so the deduction overloads above
// fail for them. These generic overloads use the iterators own value_type /
// difference_type typedefs. They SFINAE-out for pointers (keeping the overloads
// above) and are only a better match for std::iterator-derived types (same
// result), so existing code is unaffected.
template<class _It> inline
    typename _It::value_type *_Val_type(const _It&)
    {return (typename _It::value_type *)0; }

template<class _It> inline
    typename _It::difference_type *_Dist_type(const _It&)
    {return (typename _It::difference_type *)0; }

""")],
    "utility": [("        // TEMPLATE FUNCTION _Distance\n", """
// WEC7: Qt container iterators (e.g. QList<T>::iterator) are neither raw
// pointers nor derived from std::iterator, so the _Iter_cat overloads above
// fail for them. This generic overload uses the iterator own iterator_category
// typedef; it SFINAEs out for pointers (keeping the overloads above).
template<class _It> inline typename _It::iterator_category __cdecl _Iter_cat(const _It&)
    {return typename _It::iterator_category(); }
"""), ("#endif /* _UTILITY_ */", """// WEC7 reduced STL: std::min/std::max not provided; supply them.
namespace std {
    template<class _Ty> inline const _Ty& min(const _Ty& _A, const _Ty& _B) { return (_A < _B) ? _A : _B; }
    template<class _Ty> inline const _Ty& max(const _Ty& _A, const _Ty& _B) { return (_A > _B) ? _A : _B; }
}

""")],
    "xstddef": [("        // EXCEPTION MACROS\n", """        // WEC7 reduced STL: provide standard typedefs in namespace std
        using ::ptrdiff_t;
        using ::size_t;
""")],
}


def edit(text, changes):
    """Return text with every addition in place; raise if an anchor is not unique."""
    for anchor, addition in changes:
        if addition in text:
            continue
        if text.count(anchor) != 1:
            raise ValueError("anchor %r found %d times" % (anchor.strip(), text.count(anchor)))
        text = text.replace(anchor, addition + anchor)
    return text


def main(argv):
    sdk = argv[1] if len(argv) > 1 else SDK
    wince = argv[2] if len(argv) > 2 else WINCE
    inc = os.path.join(sdk, "Include", "ARMv4I")
    lib = os.path.join(sdk, "Lib", "ARMv4I")
    for name, changes in sorted(EDITS.items()):
        path = os.path.join(inc, name)
        with open(path, "rb") as f:
            old = f.read().decode("latin-1")
        new = edit(old.replace("\r\n", "\n"), changes).replace("\n", "\r\n")
        if new != old:
            with open(path, "wb") as f:
                f.write(new.encode("latin-1"))
        print("%-10s %s" % (name, "patched" if new != old else "already done"))
    # Files the SDK forgets, from Platform Builder and from this folder.
    here = os.path.dirname(os.path.abspath(__file__))
    analysis = os.path.join(inc, "CodeAnalysis")
    if not os.path.isdir(analysis):
        os.makedirs(analysis)
    common = os.path.join(wince, "public", "COMMON", "sdk", "inc", "CodeAnalysis")
    for src, dst in (
            (os.path.join(here, "iostream"), inc),
            (os.path.join(wince, "others", "cecrt", "altcecrt", "altcecrt.h"), inc),
            (os.path.join(common, "sourceannotations.h"), analysis),
            (os.path.join(common, "warnings.h"), analysis),
            (os.path.join(lib, "corelibc.lib"), os.path.join(lib, "libcmt.lib"))):
        shutil.copy(src, dst)
        print("copied %s" % os.path.basename(src))


if __name__ == "__main__":
    main(sys.argv)
