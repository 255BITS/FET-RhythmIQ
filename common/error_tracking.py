import logging

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

# Request headers whose names contain these can identify a visitor.
PERSONAL_HEADERS = ["cookie", "forwarded", "-ip", "remote-", "via", "-user"]


def init_error_tracking(dsn, **options):
    """Report uncaught exceptions and logged errors to GlitchTip."""
    # sentry-sdk 3 reports no logged errors and collects personal data unless
    # told otherwise. These options keep what version 2 did by default.
    sentry_sdk.init(
        dsn,
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        attach_stacktrace=False,
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "denylist", "terms": PERSONAL_HEADERS}},
            "http_bodies": [],
            "gen_ai": {"inputs": False, "outputs": False},
            "database_query_data": False,
            # Filters local variables named like password, token or key.
            "stack_frame_variables": {"mode": "denylist"},
        },
        **options,
    )
