import io
import sys
import collections
import collections.abc

for _n in ("MutableMapping", "Mapping", "Iterable", "Callable",
           "MutableSet", "Sequence"):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))

sys.path.insert(0, r"D:\Meta-DGTF-道生三阶模型\dgtf_memory\evals\work\repo_swe3362")
from requests.models import Response

r = Response()
r._content = bytes([0x63, 0x61, 0x66, 0xC3, 0xA9])
r.encoding = None
r.raw = io.BytesIO(r._content)
out = "".join(r.iter_content(chunk_size=1, decode_unicode=True))
print("OUT", type(out).__name__, repr(out))
