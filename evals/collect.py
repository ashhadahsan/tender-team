"""Saves real tenders for the tests. Contact names, emails and phone numbers are not saved."""

import asyncio
import pathlib
import sys

from team import ted


async def main(numbers: list[str]) -> None:
    for number in numbers:
        notice = await ted.read(number)
        path = pathlib.Path(__file__).parent / "notices" / f"{number}.json"
        path.write_text(notice.model_dump_json(indent=1), encoding="utf-8")
        print(number, len(notice.lots), "lots", sum(len(x.criteria) for x in notice.lots), "requirement texts", notice.title[:70])
        await asyncio.sleep(1)


asyncio.run(main(sys.argv[1:]))
