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

PLATFORMS = ["sensor", "device_tracker", "button", "switch", "binary_sensor", "update"]

# Aruba Central (New) API paths
API_TOKEN_PATH = "/oauth2/token"
API_APS_PATH = "/network-monitoring/v1/aps"
API_SWITCHES_PATH = "/network-monitoring/v1/switches"
API_CLIENTS_PATH = "/network-monitoring/v1/clients"
API_SITES_PATH = "/monitoring/v1/sites"
API_DEVICE_ACTION_PATH = "/device_management/v1/action/{serial}"
API_NOTIFICATIONS_PATH = "/central/v1/notifications"
API_RAPIDS_ROGUES_PATH = "/rapids/v1/rogues"
API_RAPIDS_INTERFERING_PATH = "/rapids/v1/interfering_aps"
API_WLANS_PATH = "/configuration/v2/wlan/{group_name}"
API_WLAN_PATH = "/configuration/v2/wlan/{group_name}/{wlan_name}"
API_FIRMWARE_VERSIONS_PATH = "/firmware/v1/versions"
API_FIRMWARE_UPGRADE_PATH = "/firmware/v1/upgrade"

DEVICE_TYPE_AP = "IAP"
DEVICE_TYPE_SWITCH_CX = "CX"
DEVICE_TYPE_SWITCH_ARUBA = "ArubaSwitch"
DEVICE_TYPE_GATEWAY = "MobilityController"

STATUS_UP = "Up"
STATUS_DOWN = "Down"

CONF_MONITOR_ALERTS = "monitor_alerts"
CONF_MONITOR_RAPIDS = "monitor_rapids"
CONF_MONITOR_WLANS = "monitor_wlans"

ALERT_SEVERITY_CRITICAL = "Critical"
ALERT_SEVERITY_MAJOR = "Major"
ALERT_SEVERITY_MINOR = "Minor"
ALERT_SEVERITY_WARNING = "Warning"
ALERT_SEVERITY_NORMAL = "Normal"

SCAN_INTERVAL_ALERTS = 120   # alerts don't change fast
SCAN_INTERVAL_RAPIDS = 300   # rogue detection is slow-moving
SCAN_INTERVAL_WLANS = 120
