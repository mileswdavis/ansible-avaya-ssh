"""Constants for the Aruba Central (New) integration."""

DOMAIN = "aruba_central"

CONF_BASE_URL = "base_url"
CONF_CLIENT_ID = "client_id"
CONF_CLIENT_SECRET = "client_secret"
CONF_GROUP = "group"
CONF_SITE = "site"
CONF_MONITOR_DEVICES = "monitor_devices"
CONF_MONITOR_CLIENTS = "monitor_clients"
CONF_DEVICE_FILTER = "device_filter"
CONF_CLIENT_FILTER = "client_filter"

DEFAULT_SCAN_INTERVAL = 60
TOKEN_EXPIRY_BUFFER = 300  # refresh token 5 min before it expires

PLATFORMS = ["sensor", "device_tracker", "button"]

# Aruba Central (New) API paths
API_TOKEN_PATH = "/oauth2/token"
API_APS_PATH = "/network-monitoring/v1/aps"
API_SWITCHES_PATH = "/network-monitoring/v1/switches"
API_CLIENTS_PATH = "/network-monitoring/v1/clients"
API_SITES_PATH = "/monitoring/v1/sites"
API_DEVICE_ACTION_PATH = "/device_management/v1/action/{serial}"

DEVICE_TYPE_AP = "IAP"
DEVICE_TYPE_SWITCH_CX = "CX"
DEVICE_TYPE_SWITCH_ARUBA = "ArubaSwitch"
DEVICE_TYPE_GATEWAY = "MobilityController"

STATUS_UP = "Up"
STATUS_DOWN = "Down"
