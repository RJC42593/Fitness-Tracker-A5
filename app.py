import os
import re
import secrets
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from pymongo.errors import PyMongoError

from database import init_database
from progress import build_progress_chart
from service_client import (
    AvatarServiceError,
    DateServiceError,
    ReportServiceError,
    UnitServiceError,
    format_history_dates,
    generate_avatar,
    generate_workout_report,
    weight_in_kilograms,
)
from workouts import (
    EXERCISES,
    exercise_choices,
    exercise_progress,
    find_workout,
    list_workouts,
    save_workout,
    validate_workout,
)


def create_app(test_config=None):
    settings_file = Path(__file__).with_name('.env')
    load_dotenv(settings_file, interpolate=False)

    app = Flask(__name__)
    app.logger.setLevel('INFO')
    app.secret_key = os.getenv('SECRET_KEY') or secrets.token_hex(32)
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['MONGODB_URI'] = os.getenv('MONGODB_URI', '').strip()
    app.config['MONGODB_DB'] = os.getenv('MONGODB_DB', 'fitness_tracker').strip()
    app.config['DATE_FORMAT_URL'] = os.getenv(
        'DATE_FORMAT_URL', 'http://127.0.0.1:5001/format'
    ).strip()
    app.config['UNIT_CONVERSION_URL'] = os.getenv(
        'UNIT_CONVERSION_URL', 'http://127.0.0.1:5004/convert'
    ).strip()
    app.config['AVATAR_URL'] = os.getenv(
        'AVATAR_URL', 'http://127.0.0.1:5003/avatar'
    ).strip()
    app.config['PDF_REPORT_URL'] = os.getenv(
        'PDF_REPORT_URL', 'http://127.0.0.1:5011/reports'
    ).strip()

    if test_config is not None:
        app.config.update(test_config)

    init_database(app)

    @app.get('/')
    def home():
        return render_template('home.html', title='Home')

    @app.get('/avatar')
    def avatar():
        values = {
            'initials': request.args.get('initials', '').strip(),
            'foreground': request.args.get('foreground', '#FFFFFF'),
            'background': request.args.get('background', '#2563EB'),
            'size': request.args.get('size', '128'),
        }
        error = None
        image = None

        if 'initials' in request.args:
            if not re.fullmatch(r'[A-Za-z]{1,2}', values['initials']):
                error = 'Enter one or two letters A-Z for your initials.'
            elif values['size'] not in ('64', '128', '256'):
                error = 'Choose a size of 64, 128, or 256 pixels.'
            elif not re.fullmatch(r'#[0-9A-Fa-f]{6}', values['foreground']):
                error = 'Choose a valid text color.'
            elif not re.fullmatch(r'#[0-9A-Fa-f]{6}', values['background']):
                error = 'Choose a valid background color.'
            elif values['foreground'].lower() == values['background'].lower():
                error = 'Choose different text and background colors.'
            else:
                try:
                    image = generate_avatar(
                        values['initials'], values['foreground'],
                        values['background'], int(values['size']),
                    )
                except AvatarServiceError:
                    error = 'Avatar generation is unavailable. Please try again.'

        return render_template(
            'avatar.html', title='Generate Avatar', values=values,
            error=error, image=image,
        )

    @app.route('/record', methods=['GET', 'POST'])
    def record():
        session.setdefault('csrf', secrets.token_hex(32))
        errors = {}
        status = 200

        if request.method == 'POST':
            values = request.form.to_dict()
            submitted_token = values.get('csrf', '').encode()
            expected_token = session['csrf'].encode()

            if not secrets.compare_digest(submitted_token, expected_token):
                abort(400, 'Form expired. Reload the Record Workout page.')

            workout, errors = validate_workout(values)

            if errors:
                status = 422
            else:
                try:
                    workout_id = save_workout(workout)
                except (RuntimeError, PyMongoError):
                    errors['storage'] = (
                        'We could not confirm your workout was saved. '
                        'Your entries are preserved. '
                        'Check your saved records before retrying.'
                    )
                    status = 503
                else:
                    saved_url = url_for('saved_workout', workout_id=workout_id)
                    return redirect(saved_url, code=303)
        else:
            values = {'mode': 'existing'}

        return (
            render_template(
                'record.html',
                title='Record Workout',
                values=values,
                errors=errors,
                exercises=EXERCISES,
            ),
            status,
        )

    @app.get('/history')
    def history():
        try:
            workouts = list_workouts()
        except (RuntimeError, PyMongoError):
            return (
                render_template(
                    'message.html',
                    title='Workout History unavailable',
                    message=(
                        'We could not load your saved workouts. '
                        'Reload this page when your connection is available.'
                    ),
                ),
                503,
            )

        date_warning = None
        dates = []

        for workout in workouts:
            dates.append(workout['date'])

        if dates:
            try:
                display_dates = format_history_dates(dates)
            except DateServiceError:
                display_dates = dates
                date_warning = (
                    'Date formatting is unavailable. '
                    'Your workouts are shown with their original dates.'
                )
        else:
            display_dates = []

        display_workouts = []

        for workout, display_date in zip(workouts, display_dates):
            row = dict(workout)
            row['display_date'] = display_date
            display_workouts.append(row)

        return render_template(
            'history.html',
            title='Workout History',
            workouts=display_workouts,
            date_warning=date_warning,
        )

    @app.get('/history/report')
    def workout_report():
        try:
            workouts = list_workouts()
        except (RuntimeError, PyMongoError):
            return render_template(
                'message.html', title='Workout report unavailable',
                message='We could not load your workouts. Please try again.',
            ), 503

        if not workouts:
            return render_template(
                'message.html', title='No workouts to export',
                message='Record a workout before downloading a report.',
            )

        try:
            pdf = generate_workout_report(workouts)
        except ReportServiceError:
            return render_template(
                'message.html', title='Workout report unavailable',
                message=(
                    'We could not generate your PDF report. '
                    'Check that the PDF service is running and try again. '
                    'Exercise names must use characters supported by the report font. '
                    'Your saved workouts have not changed.'
                ),
            ), 503

        return send_file(
            BytesIO(pdf), mimetype='application/pdf', as_attachment=True,
            download_name='workout-history.pdf',
        )

    @app.get('/progress')
    def progress():
        try:
            exercises = exercise_choices()
            exercise = request.args.get('exercise', 'Bench Press')

            if exercise not in exercises:
                abort(400, 'Choose an exercise from the progress page.')

            workouts = exercise_progress(exercise)
        except (RuntimeError, PyMongoError):
            return (
                render_template(
                    'message.html',
                    title='Exercise Progress unavailable',
                    message=(
                        'We could not load your exercise progress. '
                        'Reload this page when your connection is available.'
                    ),
                ),
                503,
            )

        chart_image = build_progress_chart(workouts)

        return render_template(
            'progress.html',
            title='Track Exercise Progress',
            exercises=exercises,
            exercise=exercise,
            workouts=workouts,
            chart_image=chart_image,
        )

    @app.get('/workouts/<workout_id>')
    def saved_workout(workout_id):
        try:
            workout = find_workout(workout_id)
        except (RuntimeError, PyMongoError):
            return (
                render_template(
                    'message.html',
                    title='Workout details unavailable',
                    message=(
                        'We could not load this workout. '
                        'If you just saved it, the save may already have completed. '
                        'Reload this page when your connection is available.'
                    ),
                ),
                503,
            )

        if workout is None:
            abort(404, 'Workout not found.')

        kilograms = None
        conversion_warning = None

        if request.args.get('unit') == 'kg':
            try:
                kilograms = weight_in_kilograms(workout['weight'])
            except UnitServiceError:
                conversion_warning = (
                    'Weight conversion is unavailable. '
                    'Your recorded weight is still shown in pounds. Please try again.'
                )

        return render_template(
            'saved.html',
            title='Saved Workout',
            workout=workout,
            kilograms=kilograms,
            conversion_warning=conversion_warning,
        )

    return app
