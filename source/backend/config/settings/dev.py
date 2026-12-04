import sys

from .base import *  # noqa: F401,F403
from .base import INSTALLED_APPS, MIDDLEWARE, env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# Debug toolbar shows the SQL queries of every page (week 5: find N+1).
# It is skipped while running tests so test timings and query counts stay clean.
RUNNING_TESTS = len(sys.argv) > 1 and sys.argv[1] == "test"
ENABLE_DEBUG_TOOLBAR = DEBUG and not RUNNING_TESTS and env.bool("DEBUG_TOOLBAR", default=True)

if ENABLE_DEBUG_TOOLBAR:
    try:
        import debug_toolbar  # noqa: F401
    except ImportError:
        ENABLE_DEBUG_TOOLBAR = False

if ENABLE_DEBUG_TOOLBAR:
    INSTALLED_APPS = [*INSTALLED_APPS, "debug_toolbar"]
    MIDDLEWARE = ["debug_toolbar.middleware.DebugToolbarMiddleware", *MIDDLEWARE]
    INTERNAL_IPS = ["127.0.0.1", "localhost"]
