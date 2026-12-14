"""Static checks of the public types, as seen by users of the library.

Not run by pytest: `make typecheck` (ty) checks the `assert_type` calls below.
"""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing_extensions import assert_type  # typing.assert_type needs Python 3.11

    from mijnbib import ItemInfo, Loan, MijnBibliotheek, get_item_info

    def check_public_types(mb: MijnBibliotheek) -> None:
        assert_type(get_item_info("url"), ItemInfo)

        success, loans, details = mb.extend_loans("url")
        assert_type(success, bool)
        assert_type(loans, list[Loan] | None)
        assert_type(details.get("count"), int | None)
        for ext in details.get("extension_info", []):
            assert_type(ext["title"], str)
            assert_type(ext["until"], datetime.date)

        _, _, details = mb.extend_loans_by_ids([("acc", "ext")])
        assert_type(details.get("likely_success"), bool | None)

        MijnBibliotheek("user", "pwd", login_by="bogus")  # ty: ignore[invalid-argument-type]
