"""Request dates, conversions, avatars, and reports from HTTP services."""

import base64
import json
from math import isfinite
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app


class DateServiceError(Exception):
    """The date service could not provide a complete formatted list."""


class UnitServiceError(Exception):
    """The conversion service could not provide a weight in kilograms."""


class AvatarServiceError(Exception):
    """The avatar service could not provide a PNG image."""


class ReportServiceError(Exception):
    """The report service could not provide a PDF."""


def generate_workout_report(workouts):
    records = []

    for workout in workouts:
        records.append({
            'Date': workout['date'],
            'Exercise': workout['exercise'],
            'Sets': workout['sets'],
            'Reps': workout['reps'],
            'Weight (lbs)': workout['weight'],
        })

    payload = {
        'title': 'Fitness Tracker Workout History',
        'content': [{
            'type': 'table',
            'fields': ['Date', 'Exercise', 'Sets', 'Reps', 'Weight (lbs)'],
            'records': records,
        }],
    }
    request = Request(
        current_app.config['PDF_REPORT_URL'],
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    current_app.logger.info('PDF Report Generator request: %s', json.dumps(payload))

    try:
        with urlopen(request, timeout=10) as response:
            pdf = response.read()
            content_type = response.headers.get_content_type()
    except HTTPError as error:
        error.close()
        raise ReportServiceError('The report service could not generate this PDF.') from None
    except (URLError, OSError, ValueError):
        raise ReportServiceError('The report service is unavailable.') from None

    if content_type != 'application/pdf' or not pdf.startswith(b'%PDF-'):
        raise ReportServiceError('The report service returned an invalid PDF.')

    current_app.logger.info(
        'PDF Report Generator response: application/pdf, %s bytes', len(pdf)
    )
    return pdf


def generate_avatar(initials, foreground, background, size):
    payload = {
        'initials': initials,
        'foreground': foreground,
        'background': background,
        'size': size,
    }
    request = Request(
        current_app.config['AVATAR_URL'],
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )

    current_app.logger.info('Avatar Generator request: %s', json.dumps(payload))

    try:
        with urlopen(request, timeout=3) as response:
            image = response.read()
            content_type = response.headers.get_content_type()
    except HTTPError as error:
        error.close()
        raise AvatarServiceError('Avatar generation request failed.') from None
    except (URLError, OSError, ValueError):
        raise AvatarServiceError('Avatar service is unavailable.') from None

    if content_type != 'image/png' or not image.startswith(b'\x89PNG\r\n\x1a\n'):
        raise AvatarServiceError('Avatar service returned an invalid image.')

    current_app.logger.info(
        'Avatar Generator response: image/png, %s bytes', len(image)
    )
    return base64.b64encode(image).decode('ascii')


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
