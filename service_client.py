"""Request dates and weight conversions from separate HTTP services."""

import json
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app


class DateServiceError(Exception):
    """The date service could not provide a complete formatted list."""


class UnitServiceError(Exception):
    """The conversion service could not provide a weight in kilograms."""


def format_history_dates(dates):
    payload = {'type': 'dates', 'value': dates}
    request = Request(
        current_app.config['DATE_FORMAT_URL'],
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    current_app.logger.info('Date Formatting request: %s', json.dumps(payload))

    try:
        with urlopen(request, timeout=3) as response:
            result = json.loads(response.read().decode('utf-8'))
    except HTTPError as error:
        error.close()
        raise DateServiceError('Date formatting request failed.') from None
    except (URLError, OSError, ValueError):
        raise DateServiceError('Date formatting service is unavailable.') from None

    if not isinstance(result, dict) or result.get('success') is not True:
        raise DateServiceError('Date formatting response was unsuccessful.')

    formatted = result.get('formatted')

    if not isinstance(formatted, list) or len(formatted) != len(dates):
        raise DateServiceError('Date formatting response was incomplete.')

    for value in formatted:
        if not isinstance(value, str) or not value:
            raise DateServiceError('Date formatting response contained an invalid date.')

    current_app.logger.info('Date Formatting response: %s', json.dumps(result))
    return formatted


def weight_in_kilograms(pounds):
    payload = {'value': pounds, 'from_unit': 'lb', 'to_unit': 'kg'}
    request = Request(
        current_app.config['UNIT_CONVERSION_URL'],
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    current_app.logger.info('Unit Conversion request: %s', json.dumps(payload))

    try:
        with urlopen(request, timeout=3) as response:
            result = json.loads(response.read().decode('utf-8'))
    except HTTPError as error:
        error.close()
        raise UnitServiceError('Weight conversion request failed.') from None
    except (URLError, OSError, ValueError):
        raise UnitServiceError('Weight conversion service is unavailable.') from None

    if not isinstance(result, dict) or result.get('success') is not True:
        raise UnitServiceError('Weight conversion response was unsuccessful.')

    value = result.get('value')

    if result.get('unit') != 'kg' or type(value) not in (int, float):
        raise UnitServiceError('Weight conversion response was invalid.')

    try:
        if not isfinite(value) or value < 0:
            raise UnitServiceError('Weight conversion response was invalid.')
    except OverflowError:
        raise UnitServiceError('Weight conversion response was invalid.') from None

    current_app.logger.info('Unit Conversion response: %s', json.dumps(result))
    return value
