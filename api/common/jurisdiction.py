"""Shared, deterministic territorial normalization without inferred coverage."""

import pycountry


JURISDICTION_CODE_RULES = """Use ISO 3166-1 alpha-2 countries and full ISO 3166-2 subdivisions.
LOCAL requires country_code, region_code and a stable jurisdiction_code.
REGION requires country_code and region_code, with jurisdiction_code null.
Never use URLs or free text as codes. Never infer jurisdiction from language or
from the requested route. Keep ambiguous geography UNKNOWN."""


def normalize_jurisdiction(value):
    """Repair formatting and redundant fields while retaining scope and coverage."""
    if not isinstance(value, dict):
        return value
    result = dict(value)
    for key in ('scope', 'country_code', 'region_code', 'jurisdiction_code'):
        if result.get(key):
            result[key] = str(getattr(result[key], 'value', result[key])).strip().upper()
    country = result.get('country_code')
    region = result.get('region_code')
    scope = result.get('scope')
    if scope in {'REGION', 'LOCAL'} and country and region and '-' not in region:
        candidate = f'{country}-{region}'
        if pycountry.subdivisions.get(code=candidate):
            result['region_code'] = candidate
    if scope == 'COUNTRY' and country:
        if result.get('jurisdiction_code') == country:
            result['jurisdiction_code'] = None
        countries = result.get('applicable_country_codes')
        if isinstance(countries, list) and countries and all(str(c).strip().upper() == country for c in countries):
            result['applicable_country_codes'] = []
    if scope == 'REGION' and result.get('jurisdiction_code') == region:
        result['jurisdiction_code'] = None
    return result


def validate_iso_jurisdiction(country, region):
    """Validate existence and country/subdivision consistency."""
    if country and pycountry.countries.get(alpha_2=country) is None:
        raise ValueError('country_code must identify an ISO 3166-1 country')
    if region:
        subdivision = pycountry.subdivisions.get(code=region)
        if subdivision is None or subdivision.country_code != country:
            raise ValueError('region_code must identify an ISO subdivision of country_code')


def resolve_context_jurisdiction(jurisdiction, locations):
    """Resolve UNKNOWN only from one explicit, confident, consistent location.

    This cannot recover local identifiers absent from LocationContext, and does
    not infer the role of institutions or choose between multiple locations.
    """
    if not locations or getattr(getattr(jurisdiction, 'scope', None), 'value', None) != 'UNKNOWN' or len(locations) != 1:
        return jurisdiction
    location = locations[0]
    if getattr(location.origin, 'value', location.origin) != 'explicit' or location.confidence < 0.9:
        return jurisdiction
    if location.scope.value not in {'COUNTRY', 'REGION'}:
        return jurisdiction
    try:
        return type(jurisdiction)(scope=location.scope, country_code=location.country_code,
                                  region_code=location.region_code)
    except ValueError:
        return jurisdiction
