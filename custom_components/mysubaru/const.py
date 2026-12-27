DOMAIN = "mysubaru"
CONF_WS_URL = "ws_url"
DEFAULT_WS_URL = "ws://a06ed963-mysubaru-ws:8080/ws"
RECONNECT_DELAY = 10
# How long the app may be gone, for example while it is updated, before the
# entities become unavailable.
STALE_DELAY = 60
# How often to ask the app whether the login still works.
LOGIN_CHECK_INTERVAL = 60
UPDATE_SIGNAL = "mysubaru_update"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_PIN = "pin"
CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"
CONF_REGION = "region"
CONF_API_TOKEN = "api_token"
DEFAULT_REGION = "USA"
DEFAULT_DEVICE_NAME = "Home Assistant"
# How long a remote start lasts if its climate preset doesn't say.
DEFAULT_RUN_MINUTES = 10
