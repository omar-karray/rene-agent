"""The companies check (René logic 2): a name already taken is fed back once, then renamed by code."""

import pytest

from app.seedgen.checks import plain
from app.seedgen.plan import CompanySpec
from app.seedgen.writers import CompanyAnswer, NewCompany, NewContact, companies_check, unclashed


def _answer(name: str, domain: str) -> CompanyAnswer:
    contact = NewContact(name="Odile Varenot", role="Gérante")
    company = NewCompany(
        ref="NEW-1", name=name, industry="Transport", city="Nantes", domain=domain, contacts=[contact]
    )
    return CompanyAnswer(companies=[company])


SPEC = CompanySpec(ref="NEW-1", segment="smb", seats=40, plan="pro", contract_mrr_eur=None)
TAKEN = frozenset({plain("Vandoris Logistique")})
DOMAINS = frozenset({"vandoris.test"})


def test_a_clash_is_fed_back_first_then_renamed_by_code_on_the_retry() -> None:
    check = companies_check([SPEC], TAKEN, DOMAINS)
    clash = _answer("Vandoris Logistique", "vandoris.test")
    with pytest.raises(ValueError, match="existe déjà"):
        check(clash)
    fixed = check(clash)
    [company] = fixed.companies
    assert (company.name, company.domain) == ("Vandoris Logistique Nantes", "vandoris-nantes.test")


def test_a_free_name_is_left_as_it_is_and_the_city_taken_too_gets_a_number() -> None:
    assert unclashed(_answer("Brumelis", "brumelis.test"), TAKEN, DOMAINS) == _answer(
        "Brumelis", "brumelis.test"
    )
    taken = TAKEN | {plain("Vandoris Logistique Nantes")}
    [company] = unclashed(_answer("Vandoris Logistique", "vandoris.test"), taken, DOMAINS).companies
    assert company.name == "Vandoris Logistique Nantes 2"
