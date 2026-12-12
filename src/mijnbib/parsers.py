from __future__ import annotations

import logging
import re
import urllib.parse
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any

from bs4 import BeautifulSoup, Tag

from mijnbib.errors import TemporarySiteError
from mijnbib.models import ItemInfo, Loan, Reservation

_log = logging.getLogger(__name__)


# CHEAT SHEET - BeautifulSoup (aka, things I always forget)
#
# .get_text()   It returns all the text in a document or beneath a tag, as a
#               single Unicode string. Probably preferred over .string
# .text         Seems to be shorthand for .get_text().
# .string       Typically returns the single string withing a tag, but can also
#               return None, or the string from the single-containing tag. It's
#               complicated, see also https://stackoverflow.com/a/25328374/50899


def _parse_date(date_str: str) -> date:
    """Parse a date string in DD/MM/YYYY format to a date object."""
    return datetime.strptime(date_str, "%d/%m/%Y").date()  # noqa: DTZ007


def _item_id_from_url(url: str) -> str:
    """Return the item id, i.e. the last part of the `extid` query parameter.

    Since the id is only used to differentiate between titles, the last id-like part
    is sufficient. If there is no `extid` parameter, the whole url is returned.

    >>> _item_id_from_url("https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C1144255")
    '1144255'
    """
    extid = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("extid", [url])[0]
    # parse_qs already url-decoded the value, so "%7C" (url-encoded "|") is now "|"
    return extid.split("|")[-1]


class ElementNotFoundError(AttributeError):
    """Missing html element; the message names the selector that didn't match.

    Subclasses `AttributeError`, so the parsers' `except AttributeError` still applies.
    """


def _find(parent: Tag, *args: Any, **kwargs: Any) -> Tag:
    """Like `parent.find()`, but raise a clear error instead of returning `None`.

    Without it, a missing element fails later as `'NoneType' object has no attribute ...`.

    >>> soup = BeautifulSoup("<div></div>", "html.parser")
    >>> try:
    ...     _find(soup, "span", class_="author")
    ... except ElementNotFoundError as e:
    ...     print(e)
    element not found: find('span', class_='author')
    """
    tag = parent.find(*args, **kwargs)
    if not isinstance(tag, Tag):
        arguments = ", ".join(
            [repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items()]
        )
        raise ElementNotFoundError(f"element not found: find({arguments})")
    return tag


class Parser(ABC):
    @abstractmethod
    def parse(self, html: str, *args, **kwargs) -> Any:
        pass


class LoansListPageParser(Parser):
    def parse(self, html: str, base_url: str, account_id: str) -> list[Loan]:
        """Return loans.

        >>> html_string='''
        ... <div class="my-library-user-library-account-loans__loan-wrapper">
        ... <h2>Gent Hoofdbibiliotheek</h2>
        ...
        ... <div class="card my-library-user-library-account-loans__loan my-library-user-library-account-loans__loan-type-">
        ...     <div class="my-library-user-library-account-loans__loan-content card--content">
        ...     <div class="my-library-user-library-account-loans__loan-cover card--cover">
        ...         <img class="my-library-user-library-account-loans__loan-cover-img card--cover-img"
        ...         src="https://webservices.bibliotheek.be/index.php?func=cover&amp;ISBN=9789000359325&amp;VLACCnr=10157217&amp;CDR=&amp;EAN=&amp;ISMN=&amp;EBS=&amp;coversize=medium"
        ...         alt="Erebus">
        ...     </div>
        ...     <div class="my-library-user-library-account-loans__loan-intro card--intro">
        ...         <div
        ...         class="my-library-user-library-account-loans__loan-type-label card--type-label atalog-item-icon catalog-item-icon--book">
        ...         Boek</div>
        ...         <h3 class="my-library-user-library-account-loans__loan-title card--title"><a
        ...             href="https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C1324927">Erebus</a></h3>
        ...     </div>
        ...     </div>
        ...     <div class="my-library-user-library-account-loans__loan-footer card--footer">
        ...     <div class="author">
        ...         Palin, Michael
        ...     </div>
        ...     <div class="my-library-user-library-account-loans__loan-days card--days ">
        ...         Nog 23 dagen
        ...     </div>
        ...     <div class="my-library-user-library-account-loans__loan-from-to card--from-to">
        ...         <div>
        ...         <span>Van</span>
        ...         <span>25/11/2023</span>
        ...         </div>
        ...         <div>
        ...         <span>Tot en met</span>
        ...         <span>23/12/2023</span>
        ...         </div>
        ...     </div>
        ...     <div class="my-library-user-library-account-loans__extend-loan card--extend-loan">
        ...         <div>
        ...         <input type="checkbox" id="6207416" value="6207416" data-renew-loan="">
        ...         <label for="6207416">Selecteren</label>
        ...         </div>
        ...         <a href="/mijn-bibliotheek/lidmaatschappen/123456/uitleningen/verlengen?loan-ids=6207416">Verleng</a>
        ...     </div>
        ...     </div>
        ... </div>
        ... </div>
        ... '''
        >>> LoansListPageParser().parse(html_string,"https://city.bibliotheek.be","123456") # doctest: +NORMALIZE_WHITESPACE
        [Loan(title='Erebus', loan_from=datetime.date(2023, 11, 25), loan_till=datetime.date(2023, 12, 23),
            author='Palin, Michael', type='Boek', extendable=True,
            extend_url='https://city.bibliotheek.be/mijn-bibliotheek/lidmaatschappen/123456/uitleningen/verlengen?loan-ids=6207416',
            extend_id='6207416', branchname='Gent Hoofdbibiliotheek', id='1324927',
            url='https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C1324927',
            cover_url='https://webservices.bibliotheek.be/index.php?func=cover&ISBN=9789000359325&VLACCnr=10157217&CDR=&EAN=&ISMN=&EBS=&coversize=medium',
            account_id='123456')]
        """

        loans = []
        soup = BeautifulSoup(html, "html.parser")

        loansection_div = soup.find(
            "div", class_="my-library-user-library-account-loans__loan-wrapper"
        )
        if not loansection_div:
            error_msg = (
                "Er is een fout opgetreden bij het ophalen van informatie uit het "
                "bibliotheeksysteem. Probeer het later opnieuw."
            )
            # Sometimes, this error is present
            if soup.find(string=re.compile(error_msg)) is not None:
                raise TemporarySiteError(
                    f"Loans or reservations can not be retrieved. Site reports: {error_msg}"
                )
                # _log.warning(
                #     f"Loans or reservations can not be retrieved. Site reports: {error_msg}"
                # )
            return loans

        # Unfortunately, the branch names are interwoven siblings of the loans,
        # so we have to parse all items as we go along, and track branch name
        children = loansection_div.find_all(recursive=False)
        branch_name = "??"
        for child in children:
            if child.name == "h2":  # we expect this to be the first child
                branch_name = child.get_text().strip()
            elif child.name == "div":  # loan div
                # we convert child soup object to string, so called function
                # can be used also easily for unit tests
                loan = self._get_loan_info_from_div(
                    str(child), base_url, branch_name, account_id
                )
                loans.append(loan)
            else:
                # should not happen, fail gracefully for now.
                _log.warning("Unexpected html structure. Did not find loan nor branch.")
        _log.debug("Number of loans found: %s", len(loans))
        return loans

    @staticmethod
    def _get_loan_info_from_div(
        loan_div_html: str, base_url: str, branch: str, acc_id: str
    ) -> Loan:
        """Return loan from html loan_div blob."""
        loan_div = BeautifulSoup(loan_div_html, "html.parser")
        loan = {}

        try:
            loan_h3 = _find(
                loan_div,
                "h3",
                class_="my-library-user-library-account-loans__loan-title card--title",
            )
            loan_a = _find(loan_h3, "a")
            loan["title"] = loan_a.get_text().strip()
            loan["url"] = loan_a["href"]
            loan["id"] = _item_id_from_url(loan_a["href"])
        except AttributeError:
            _log.warning("Unexpected html structure. Ignoring loan title, url and id")

        try:
            loan["author"] = _find(loan_div, "div", class_="author").get_text().strip()
        except AttributeError:
            loan["author"] = ""  # Likely, not all loans have an author

        try:
            loan["type"] = (
                _find(
                    loan_div,
                    "div",
                    class_="my-library-user-library-account-loans__loan-type-label",
                )
                .get_text()
                .strip()
            )
        except AttributeError:
            loan["type"] = ""  # Not all loans have a type

        try:
            loan["cover_url"] = _find(
                loan_div, "img", class_="my-library-user-library-account-loans__loan-cover-img"
            )["src"]
        except (AttributeError, KeyError):
            # AttributeError: no img, KeyError: img without src
            loan["cover_url"] = ""

        try:
            fromto_div = _find(
                loan_div,
                "div",
                class_="my-library-user-library-account-loans__loan-from-to",
            )
            from_ = fromto_div.find_all("span")[1].get_text().strip()
            to_ = fromto_div.find_all("span")[3].get_text().strip()
            loan["loan_from"] = _parse_date(from_)
            loan["loan_till"] = _parse_date(to_)
        except (AttributeError, IndexError, ValueError):
            # IndexError: fewer spans than expected, ValueError: unexpected date format
            _log.warning("Unexpected html structure. Ignoring loan start and end date")

        # When extendability can not be determined, `extendable` stays None (see Loan defaults)
        extend_loan_div = loan_div.find("div", class_="card--extend-loan")
        if extend_loan_div is None:
            pass  # no extend section
        elif extend_loan_div.get_text().strip() == "Verlengen niet mogelijk":
            loan["extendable"] = False
        elif extend_loan_div.a is not None:
            # Case 1: UI where "Verleng" button is present
            extend_url = urllib.parse.urljoin(base_url, extend_loan_div.a.get("href", ""))
            if "loan-ids=" in extend_url:
                loan["extendable"] = True
                loan["extend_url"] = extend_url
                loan["extend_id"] = extend_url.split("loan-ids=")[1]
        elif extend_loan_div.input is not None:
            # Case 2: UI where "Verleng" button is NOT present, but a checkbox is
            extend_id = extend_loan_div.input.get("id")
            extend_url = (
                f"/mijn-bibliotheek/lidmaatschappen/{acc_id}/uitleningen/verlengen"
                + f"?loan-ids={extend_id}"
            )
            loan["extendable"] = True
            loan["extend_url"] = urllib.parse.urljoin(base_url, extend_url)
            loan["extend_id"] = extend_id

        loan["branchname"] = branch

        return Loan(
            title=loan.get("title", ""),
            loan_from=loan.get("loan_from", None),
            loan_till=loan.get("loan_till", None),
            author=loan.get("author", ""),
            type=loan.get("type", ""),
            extendable=loan.get("extendable", None),
            extend_url=loan.get("extend_url", ""),
            extend_id=loan.get("extend_id", ""),
            branchname=loan.get("branchname", ""),
            id=loan.get("id", ""),
            url=loan.get("url", ""),
            cover_url=loan.get("cover_url", ""),
            account_id=acc_id,
        )


class ReservationsPageParser(Parser):
    def parse(self, html: str) -> list[Reservation]:
        """Return list of holds.

        >>> html_string='''
        ... <div class="my-library-user-library-account-holds__hold-wrapper">
        ...   <div class="my-library-user-library-account-holds__hold card">
        ...     <div class="my-library-user-library-account-holds__hold-first card--first-section">
        ...       <p>Aangevraagd op 25/11/2023</p>
        ...       <p> Aanvraag geldig tot 24/11/2024</p>
        ...     </div>
        ...     <div class="my-library-user-library-account-holds__hold-second card--second-section">
        ...       <div class="catalog-item-small-teaser">
        ...         <div class="catalog-item-small-teaser__image">
        ...           <a href="https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C12345"
        ...             target="_blank" title="Vastberaden!"><img
        ...               src="https://city.bibliotheek.be/themes/custom/library_portal_theme/assets/img/placeholder_book.png"
        ...               alt="Vastberaden!"></a>
        ...         </div>
        ...          <div class="catalog-item-small-teaser__content">
        ...           <h2 class="catalog-item-small-teaser__title">
        ...             <a href="https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C12345"
        ...               target="_blank">Vastberaden!</a>
        ...           </h2>
        ...           <div class="catalog-item-small-teaser__authors">
        ...             John Doe
        ...           </div>
        ...         </div>
        ...       </div>
        ...     </div>
        ...     <div class="my-library-user-library-account-holds__hold-third card--third-section">
        ...       <p><i class="fa fa-map-marker" aria-hidden="true"></i> Locatie: <strong>MyCity</strong></p>
        ...     </div>
        ...     <div class="my-library-user-library-account-holds__hold-fourth card--fourth-section">
        ...       <h3><i class="fa fa-circle" aria-hidden="true"></i> Onderweg naar jouw bibliotheek</h3>
        ...       <p><i class="fa fa-bell" aria-hidden="true"></i> Je ontvangt een melding wanneer je reservering klaar is om af te
        ...         halen</p>
        ...     </div>
        ...   </div>
        ... </div>
        ... '''
        >>> ReservationsPageParser().parse(html_string) # doctest: +NORMALIZE_WHITESPACE
        [Reservation(title='Vastberaden!', type='', url='https://city.bibliotheek.be/resolver.ashx?extid=%7Cwise-oostvlaanderen%7C12345',
            author='John Doe', location='MyCity', available=False, available_till=None,
            request_on=datetime.date(2023, 11, 25), valid_till=datetime.date(2024, 11, 24))]
        """
        holds = []
        soup = BeautifulSoup(html, "html.parser")

        holds_section_div = soup.find(
            "div", class_="my-library-user-library-account-holds__hold-wrapper"
        )
        if not holds_section_div:
            return holds

        children = holds_section_div.find_all(recursive=False)
        # child is "class==my-library-user-library-account-holds__hold card"
        for child in children:
            hold = {}

            try:
                content_div = _find(child, "div", class_="catalog-item-small-teaser__content")
                hold["type"] = _find(content_div, "span").get_text().strip()
            except AttributeError:
                pass  # some holds don't have a type

            try:
                request_on = (
                    _find(child, "p", string=re.compile(r"Aangevraagd op"))
                    .get_text()
                    .replace("Aangevraagd op ", "")
                    .strip()
                )
                hold["request_on"] = _parse_date(request_on)
            except (AttributeError, ValueError):
                _log.warning("Unexpected html structure. Ignoring hold request date")

            try:
                valid_till = (
                    _find(child, "p", string=re.compile(r"Aanvraag geldig tot"))
                    .get_text()
                    .replace("Aanvraag geldig tot ", "")
                    .strip()
                )
            except AttributeError:
                pass  # once available, date not present anymore
            else:
                try:
                    hold["valid_till"] = _parse_date(valid_till)
                except ValueError:
                    _log.warning("Unexpected date format. Ignoring hold valid till date")

            try:
                hold_h2 = _find(child, "h2", class_="catalog-item-small-teaser__title")
                hold_a = _find(hold_h2, "a")
                hold["title"] = hold_a.get_text().strip()
                hold["url"] = hold_a["href"]
            except AttributeError:
                _log.warning("Unexpected html structure. Ignoring hold title and url")

            try:
                hold["author"] = (
                    _find(child, "div", class_="catalog-item-small-teaser__authors")
                    .get_text()
                    .strip()
                )
            except AttributeError:
                pass  # likely, not all items have an author

            try:
                hold_div = _find(
                    child,
                    "div",
                    class_="my-library-user-library-account-holds__hold-third card--third-section",
                )
                hold["location"] = _find(hold_div, "strong").get_text().strip()
            except AttributeError:
                _log.warning("Unexpected html structure. Ignoring hold location.")

            try:
                hold_div = _find(
                    child,
                    "div",
                    class_="my-library-user-library-account-holds__hold-fourth card--fourth-section",
                )
                hold["available"] = (
                    "Klaar om af te halen" in _find(hold_div, "h3").get_text().strip()
                )
                if hold["available"] is True:
                    date_info_end = _find(hold_div, "strong").get_text().strip()
                    hold["endavailable"] = _parse_date(date_info_end)
            except (AttributeError, ValueError):
                _log.warning("Unexpected html structure. Ignoring hold availability.")

            reservation = Reservation(
                title=hold.get("title", ""),
                type=hold.get("type", ""),
                url=hold.get("url", ""),
                author=hold.get("author", ""),
                location=hold.get("location", ""),
                available=hold.get("available", False),
                available_till=hold.get("endavailable", None),
                request_on=hold.get("request_on", None),
                valid_till=hold.get("valid_till", None),
            )
            holds.append(reservation)
        _log.debug("Number of holds found: %s", len(holds))
        return holds


class ExtendResponsePageParser(Parser):
    def parse(self, html) -> dict:
        """For dict structure, see the called method."""
        html_blob = self._extract_html_from_response_script_tag(html)
        return self._parse_extend_response_status_blob(html_blob)

    @staticmethod
    def _extract_html_from_response_script_tag(html: str):
        """Return html-encoded data from ajax encoded data.

        The extending loan response contains the result in a ajax script thingy.
        This function extracts the part we are interested in and returns the decoded html.
        See the tests for an example.
        """

        def find_between(s: str, start: str, end: str):
            # find_between("aabbcc", "aa", "cc") returns "bb"
            return s[s.find(start) + len(start) : s.rfind(end)]

        # find relevant snippet
        soup = BeautifulSoup(html, "html.parser")
        script_txt = _find(
            soup, "script", string=re.compile(r"(Statusbericht|Foutmelding)")
        ).get_text()
        script_txt = find_between(script_txt, '"data":"', '","settings')

        # decode
        html_blob = script_txt.replace(r"\/", "/")
        html_blob = bytes(html_blob, "ascii").decode("unicode_escape")

        return html_blob

    @staticmethod
    def _parse_extend_response_status_blob(html_string: str) -> dict:
        """Return details on loans that where extended succesfully.

        >>> html_string = '''
        ... <div role="contentinfo" aria-label="Statusbericht" class="messages messages--status">
        ...   <i class="icon fa-solid fa-check" aria-hidden="true"></i>
        ...   <div role="alert">
        ...     <div class="messages--text">
        ...       <h2 class="visually-hidden">Statusbericht</h2>
        ...       <p>Deze uitleningen werden succesvol verlengd:</p>
        ...       <ul>
        ...         <li>"<em class="placeholder">Boek titel 1</em>" tot 13/01/2024.</li>
        ...         <li>"<em class="placeholder">Boek titel 2</em>" tot 13/01/2025.</li>
        ...       </ul>
        ...     </div>
        ...   </div>
        ... </div>
        ... '''
        >>> ExtendResponsePageParser._parse_extend_response_status_blob(html_string) # doctest: +NORMALIZE_WHITESPACE
        {'likely_success': True, 'count': 2, 'extension_info':
            [{'title': 'Boek titel 1', 'until': datetime.date(2024, 1, 13)},
             {'title': 'Boek titel 2', 'until': datetime.date(2025, 1, 13)}]}
        """
        # NOTE: Unclear when & what response when no success (500 server crash on most tests with
        #       different IDs and combinations)
        count = 0
        extension_info = []
        success = False
        soup = BeautifulSoup(html_string, "html.parser")
        try:
            div = _find(soup, "div", class_="messages--text")
            lis = div.find_all("li")
            if lis and "werden succesvol verlengd" in _find(div, "p").get_text():
                success = True
                count = len(lis)
                for li in lis:
                    until = li.get_text().rsplit(" ", 1)[-1].strip(".")
                    until = _parse_date(until)
                    extension_info.append(
                        {"title": _find(li, "em").get_text(), "until": until}
                    )
            if lis and "Er ging iets fout bij het verlengen" in lis[0].get_text():
                # Probably, messages could be mix of success and failures. However, unclear.
                # So, just play safe and report it was no success at all
                count = 0
                success = False
        except AttributeError as e:
            _log.debug(f"Could not parse extend response status blob: {e}")
            _log.warning("Unexpected html structure. Reporting 0 extensions; could be wrong")

        return {"likely_success": success, "count": count, "extension_info": extension_info}


class ItemDetailParser(Parser):
    def parse(self, html: str, url: str) -> ItemInfo:
        soup = BeautifulSoup(html, "html.parser")

        series = self._resolve_series(soup)
        series_number = self._resolve_series_number(soup)
        type_ = self._resolve_type(soup)
        cover = self._resolve_cover_link(soup)
        title = self._resolve_title(soup)
        isbn = self._resolve_isbn(soup)

        return ItemInfo(
            url=url,
            title=title,
            series_name=series,
            series_number=series_number,
            type=type_,
            cover_url=cover,
            isbn=isbn,
        )

    @staticmethod
    def _resolve_series(soup: BeautifulSoup) -> str:
        """Returns the series name ('Reeks'), or "" if none.

        Note that there could actually be multiple series. In that case,
        we (generally) just take the first one.
        """
        series_div = soup.find("div", attrs={"class": "catalog-item-full__series"})
        if series_div is not None and series_div.a is not None:
            series_str = series_div.a.text.strip().replace("\n", "")
            try:
                # looks like: "De avonturen van Urbanus ;#42"
                series_str, _number = series_str.split(";", maxsplit=1)
            except ValueError:
                pass
            return series_str
        return ""

    @staticmethod
    def _resolve_series_number(soup: BeautifulSoup) -> int | None:
        """Returns the series number, or None if none.

        The series number is typically shown as '; #3' next to the series name,
        where the number appears after the series link in the div's text.
        """
        series_div = soup.find("div", attrs={"class": "catalog-item-full__series"})
        if series_div is not None:
            # The full text looks like: "In de reeks: De belevenissen van Jommeke ; #3"
            full_text = series_div.get_text()
            # Look for pattern like "; #3" or ";3" at the end
            match = re.search(r";\s*#?(\d+)\s*$", full_text)
            if match:
                return int(match.group(1))
        return None

    @staticmethod
    def _resolve_title(soup: BeautifulSoup) -> str:
        """Returns title, or "" if none."""
        try:
            title = _find(soup, "h1", class_="catalog-item-full__title").text.strip()
        except AttributeError:
            title = ""
        return title

    @staticmethod
    def _resolve_type(soup: BeautifulSoup) -> str:
        """Returns the loan type, or "" if none."""
        format_div = soup.find("div", attrs={"class": "catalog-item-full__format"})
        if format_div is not None:
            type_str = format_div.text.strip().replace("\n", "")
            return type_str
        return ""

    @staticmethod
    def _resolve_cover_link(soup: BeautifulSoup) -> str:
        """Returns the cover link, or "" if none."""
        try:
            image_div = _find(soup, "div", class_="catalog-item-full__image")
            cover_link = _find(image_div, "img")["src"]
        except (AttributeError, KeyError):
            # no image div, no img in it, or img without src
            cover_link = ""
        return cover_link

    @staticmethod
    def _resolve_isbn(soup: BeautifulSoup) -> str:
        """Returns the isbn, or "" if none."""
        # ISBN is in a row div with structure:
        # <div class="row"><span class="label">ISBN</span><span class="items"> 9789462100534 </span></div>
        for row in soup.find_all("div", class_="row"):
            label_span = row.find("span", class_="label")
            if label_span and label_span.get_text(strip=True) == "ISBN":
                items_span = row.find("span", class_="items")
                if items_span:
                    return items_span.get_text(strip=True)
        return ""
