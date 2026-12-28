<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/mysubaru/brand/dark_logo%402x.png">
  <img alt="MySubaru for Home Assistant" src="custom_components/mysubaru/brand/logo%402x.png" height="96">
</picture>

# MySubaru Websocket integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Validate](https://github.com/alex-savin/hassio-integration-mysubaru/actions/workflows/validate.yml/badge.svg)](https://github.com/alex-savin/hassio-integration-mysubaru/actions/workflows/validate.yml)

Home Assistant integration that connects to the MySubaru Websocket App, receives vehicle data as soon as the app has it, and provides entities and services for monitoring and controlling your Subaru.

## Prerequisites

- Home Assistant 2024.11 or newer
- The **[MySubaru Websocket app](https://github.com/alex-savin/hassio-apps/tree/main/mysubaru-ws)**, version 1.5.0 or newer recommended. Apps were called add-ons before Home Assistant 2026.2, and need Home Assistant OS or a supervised installation.
- A MySubaru account with an active subscription, and its PIN

The app logs in to MySubaru and provides the state of your vehicles over a websocket. This integration connects to it and creates the entities.

### Install the app

1. Add the app repository to Home Assistant:

   [![Add the repository to your Home Assistant instance.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Falex-savin%2Fhassio-apps)

   Or open the app store in the settings, click the three dots (⋮) → **Repositories**, and add `https://github.com/alex-savin/hassio-apps`.
2. Install **MySubaru Websocket** and start it.

The app needs no configuration: your MySubaru credentials are entered in the integration. Its options are described in the [app documentation](https://github.com/alex-savin/hassio-apps/tree/main/mysubaru-ws).

## Install the integration

### HACS (recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=alex-savin&repository=hassio-integration-mysubaru&category=integration)

1. Click the button above. Or open HACS, click the three dots → **Custom repositories**, and add `https://github.com/alex-savin/hassio-integration-mysubaru` with the category **Integration**.
2. Download **MySubaru Websocket**.
3. Restart Home Assistant.

### Manual

1. Download `mysubaru.zip` from the [latest release](https://github.com/alex-savin/hassio-integration-mysubaru/releases/latest), and extract it to `custom_components/mysubaru` in your Home Assistant configuration directory.
2. Restart Home Assistant.

## Configuration

Home Assistant finds the app by itself (app version 1.5.0 or newer): go to **Settings → Devices & services**, and add the discovered **MySubaru Websocket**. If it isn't there, click **Add integration** and search for it.

| Field | Description |
|-------|-------------|
| Email, password, PIN | Those of your MySubaru account |
| Country | United States or Canada |

The section **Advanced** is usually not needed:

| Field | Description |
|-------|-------------|
| App address | The default, `ws://a06ed963-mysubaru-ws:8080/ws`, is right if the app runs on the same Home Assistant. For another host, see the port configuration in the app documentation |
| API token | Only if `api_token` is set in the app |
| Device name | The name of this installation in the device list of your MySubaru account |
| Device ID | How MySubaru recognizes this installation. Leave it empty to get a new one, which has to be verified with a code |

If MySubaru doesn't know this installation yet, it wants a verification code. Choose whether you get it by email or text message, and enter it in the next step. You can also request a new code there. The entities appear once the app has loaded your vehicles.

### Signing in again

If you change your MySubaru password or PIN, or if MySubaru wants a new verification code, Home Assistant asks you to sign in again, and only for what is missing. Your entities and automations stay as they are.

To change the account, the app address or the API token yourself, use **Reconfigure**.

If MySubaru warns that it is about to lock your account, check the password in the MySubaru app on your phone before you try again.

## Entities (per vehicle)

### Sensors
- Odometer (miles)
- Fuel Level (%)
- Range (km)
- Average MPG
- EV State of Charge (%): plug-in hybrids only
- EV Range (miles): plug-in hybrids only
- Tire Pressure Status (with per-tire PSI in attributes)
- Last Reported: when the vehicle sent its data (needs app version 1.3.0 or newer)

### Binary Sensors
- Doors Open (with per-door states in attributes)
- Windows Open (with per-window states in attributes)
- Locked (with per-door lock states in attributes). As for every lock sensor in Home Assistant, `on` means unlocked
- Troubles (active trouble codes with descriptions)

### Lock
- Aggregated door lock with remote lock/unlock commands

### Device Tracker
- GPS location with heading

### Select
- Climate Profile: the climate preset that **Remote Start** uses, one of Subaru's or your own. The preset of the quick start button in the MySubaru app is marked with "Quick Start". The selection is kept across restarts

### Buttons
- Lock / Unlock Doors
- Remote Start / Remote Stop (if the vehicle supports it)
- Start Charging (plug-in hybrids only)
- Update Location (makes the vehicle send its position and current state)
- Horn Start / Horn Stop
- Lights Start / Lights Stop
- Cancel Lock / Cancel Unlock / Cancel Engine Start / Cancel Lights / Cancel Horn & Lights
- Start Trip Log / Stop Trip Log

### Switches
- Valet Mode
- GeoFence Alerts
- Speed Fence Alerts
- Curfew Alerts

Only the state of Valet Mode is read from MySubaru, once at startup. The other switches start as `off`, and then show the last command that you sent from Home Assistant.

## Dashboard cards

<img alt="The car card in the light and the dark theme, and the compact card" src="assets/cards.png" width="720">

The integration brings two cards, with nothing else to install. Edit a dashboard, add a card, search for "MySubaru" in the list of cards, and choose your car. If the cards aren't in the list after an update, reload the page.

| Card | Shows |
|------|-------|
| MySubaru car (`custom:mysubaru-car-card`) | The car from above with everything that is open, the tire pressures, fuel or battery, range, and when the car last reported. Buttons for lock, unlock, remote start, location and lights |
| MySubaru compact (`custom:mysubaru-compact-card`) | One row with what matters most right now, and buttons for lock, unlock and remote start |

- **Lock** and **Unlock** are always both there, because the car doesn't report every time it is locked or unlocked with the key.
- **Unlock** needs a second tap within four seconds, so that a stray tap doesn't open the car.
- **Start** first asks for the climate profile and how long the engine should run. It suggests the profile selected in Climate Profile; choosing another one here doesn't change that entity, which the **Remote Start** button uses. The run time needs app version 1.6.0 or newer.
- **Lights** first asks whether to use the lights only or the horn, too, and can stop them. MySubaru has no other settings for this.
- While the engine runs or the car signals, a strip shows what is going on, with a **Stop** button. MySubaru doesn't tell when a signal ends, so the strip disappears after two minutes.
- MySubaru doesn't tell whether the engine is still running, so the time left is an estimate. It only covers starts from this Home Assistant.
- The round arrow does the same as **Update Location**: it wakes up the car, so don't use it all the time.
- The cards are in English only.

Both cards have the same options:

| Option | Description |
|--------|-------------|
| `device_id` | The car. Without it, the card shows the first one |
| `name` | A name to show instead of the device's |

The theme variable `mysubaru-accent` changes the color of the buttons and bars.

## Services

Parameterized commands and data queries are available as services (actions) under `mysubaru.*`. All of them except `refresh_vehicles` need the `vin` of the vehicle, which is an attribute of the entities:

| Service | Description |
|---------|-------------|
| `mysubaru.remote_start` | Start the engine with a climate profile (`climate_profile`) for 1, 5 or 10 minutes (`run_time`, needs app version 1.6.0 or newer) |
| `mysubaru.get_trips` | Retrieve trip history |
| `mysubaru.get_recalls` | Retrieve recall information |
| `mysubaru.get_warning_lights` | Retrieve active warning lights |
| `mysubaru.get_roadside_assistance` | Retrieve roadside assistance info |
| `mysubaru.get_model_info` | Retrieve model, trim, and features |
| `mysubaru.get_favorite_pois` | Retrieve saved favorite POIs |
| `mysubaru.get_valet_settings` | Retrieve valet mode settings |
| `mysubaru.get_geofence_settings` | Retrieve geofence alert settings |
| `mysubaru.get_speedfence_settings` | Retrieve speed fence settings |
| `mysubaru.get_curfew_settings` | Retrieve curfew alert settings |
| `mysubaru.get_ev_charge_settings` | Retrieve EV charging settings |
| `mysubaru.send_poi` | Send a POI to vehicle navigation |
| `mysubaru.save_favorite_poi` | Save a favorite POI |
| `mysubaru.set_geofence` | Create a geofence boundary alert |
| `mysubaru.set_speedfence` | Set a speed limit alert |
| `mysubaru.set_curfew` | Set a curfew alert schedule |
| `mysubaru.delete_trip` | Delete a recorded trip |
| `mysubaru.delete_geofence` | Delete a geofence zone |
| `mysubaru.request_roadside_assistance` | Request roadside help |
| `mysubaru.refresh_vehicles` | Force refresh vehicle list |

The `get_*` services return their result as an event, which automations can use as a trigger.

## Events

| Event | Description |
|-------|-------------|
| `mysubaru_updated` | Fired on each vehicle state update |
| `mysubaru_trouble` | Fired when trouble codes are added/cleared |
| `mysubaru_command_status` | Fired on command status changes |
| `mysubaru_trips` | Fired with trip data from `get_trips` service |
| `mysubaru_recalls` | Fired with recall data from `get_recalls` service |
| `mysubaru_warning_lights` | Fired with warning light data from `get_warning_lights` service |
| `mysubaru_roadside_assistance` | Fired with roadside assistance info from `get_roadside_assistance` service |
| `mysubaru_model_info` | Fired with model, trim and features from `get_model_info` service |
| `mysubaru_favorite_pois` | Fired with the saved POIs from `get_favorite_pois` service |
| `mysubaru_*_settings` | Fired with settings data from `get_*_settings` services |

## Automation examples

Replace `your_car` with the name of your vehicle in the entity IDs, and `mobile_app_your_phone` with your own notification service.

The vehicle doesn't report every change at once, so a state can be out of date. See [Is the data current?](#is-the-data-current)

### Remind if doors are open after you arrive home
```yaml
alias: Subaru door reminder at home
triggers:
  - trigger: state
    entity_id: binary_sensor.your_car_doors_open
    to: 'on'
    for: '00:05:00'
conditions:
  - condition: state
    entity_id: device_tracker.your_car_location
    state: 'home'
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "Subaru doors open"
      message: "{{ state_attr('binary_sensor.your_car_doors_open', 'friendly_name') }} still shows doors open."
```

### Remind if any doors/windows are open when locking up for the night
```yaml
alias: Subaru close up reminder
triggers:
  - trigger: time
    at: '22:30:00'
conditions:
  - condition: or
    conditions:
      - condition: state
        entity_id: binary_sensor.your_car_doors_open
        state: 'on'
      - condition: state
        entity_id: binary_sensor.your_car_windows_open
        state: 'on'
actions:
  - action: persistent_notification.create
    data:
      title: "Subaru not secured"
      message: >-
        Doors: {{ states('binary_sensor.your_car_doors_open') }},
        Windows: {{ states('binary_sensor.your_car_windows_open') }}.
        Please close and lock the vehicle.
```

### Notify on new Subaru trouble codes
```yaml
alias: Subaru trouble alert
triggers:
  - trigger: event
    event_type: mysubaru_trouble
    event_data:
      event: added
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "⚠️ {{ trigger.event.data.vehicle_name }} Trouble Detected"
      message: "{{ trigger.event.data.code }}: {{ trigger.event.data.description }}"
      data:
        tag: "subaru-trouble-{{ trigger.event.data.code }}"
        actions:
          - action: URI
            title: "View Details"
            uri: "/lovelace/vehicles"
```

### Notify when trouble codes are cleared
```yaml
alias: Subaru trouble cleared
triggers:
  - trigger: event
    event_type: mysubaru_trouble
    event_data:
      event: cleared
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "✅ {{ trigger.event.data.vehicle_name }} Trouble Cleared"
      message: "{{ trigger.event.data.code }}: {{ trigger.event.data.description }} has been resolved"
      data:
        tag: "subaru-trouble-{{ trigger.event.data.code }}"
```

### Auto-lock car if unlocked for more than 5 minutes
```yaml
alias: Subaru auto-lock after 5 minutes
description: Automatically locks the car if it remains unlocked for 5 minutes
triggers:
  - trigger: state
    entity_id: lock.your_car_lock
    to: 'unlocked'
    for: '00:05:00'
conditions:
  # Optional: only auto-lock when at home
  - condition: state
    entity_id: device_tracker.your_car_location
    state: 'home'
actions:
  - action: lock.lock
    target:
      entity_id: lock.your_car_lock
  - action: notify.mobile_app_your_phone
    data:
      title: "🔒 Subaru Auto-Locked"
      message: "Your car was unlocked for 5 minutes and has been automatically locked."
mode: single
```

### Log all trouble events to the logbook
```yaml
alias: Log Subaru trouble
triggers:
  - trigger: event
    event_type: mysubaru_trouble
actions:
  - action: logbook.log
    data:
      name: "{{ trigger.event.data.vehicle_name }}"
      message: "{{ trigger.event.data.event }} trouble: {{ trigger.event.data.code }}: {{ trigger.event.data.description }}"
```

### Send Telegram notification on trouble codes

The Telegram bot integration creates a notify entity for each allowed chat ID. Use `notify.send_message` with your entity. To send to a topic of a group, use `telegram_bot.send_message` with `message_thread_id` instead:

```yaml
alias: Subaru Telegram trouble alert
description: Send a Telegram message when a new trouble code is detected
triggers:
  - trigger: event
    event_type: mysubaru_trouble
    event_data:
      event: added
actions:
  - action: notify.send_message
    target:
      entity_id: notify.telegram_your_chat  # Replace with your Telegram notify entity
    data:
      title: "⚠️ {{ trigger.event.data.vehicle_name }} Trouble Detected"
      message: |
        *New trouble code detected*
        🚗 Vehicle: {{ trigger.event.data.vehicle_name }}
        🔧 Code: `{{ trigger.event.data.code }}`
        📝 Description: {{ trigger.event.data.description }}
```

### Send Telegram notification with location when car moves
```yaml
alias: Subaru Telegram location update
description: Send a Telegram message with car location when it moves significantly
triggers:
  - trigger: state
    entity_id: device_tracker.your_car_location
conditions:
  - condition: template
    value_template: "{{ trigger.from_state.state != trigger.to_state.state }}"
actions:
  - action: telegram_bot.send_location
    data:
      latitude: "{{ state_attr('device_tracker.your_car_location', 'latitude') }}"
      longitude: "{{ state_attr('device_tracker.your_car_location', 'longitude') }}"
      message_thread_id: 123  # Optional: send to a specific topic/thread
  - action: notify.send_message
    target:
      entity_id: notify.telegram_your_chat  # Replace with your Telegram notify entity
    data:
      message: |
        🚗 *{{ state_attr('device_tracker.your_car_location', 'friendly_name') }}* moved
        📍 New location: {{ states('device_tracker.your_car_location') }}
        🔋 Fuel: {{ states('sensor.your_car_fuel_level') }}%
        📏 Odometer: {{ states('sensor.your_car_odometer', with_unit=True) }}
mode: single
```

### Daily Telegram status summary
```yaml
alias: Subaru daily Telegram summary
description: Send a daily summary of your car's status via Telegram
triggers:
  - trigger: time
    at: "08:00:00"
actions:
  - action: notify.send_message
    target:
      entity_id: notify.telegram_your_chat  # Replace with your Telegram notify entity
    data:
      title: "🚗 Daily Subaru Status"
      message: |
        *Good morning! Here's your car status:*
        
        🔐 Locked: {{ states('lock.your_car_lock') }}
        🚪 Doors: {{ 'Open' if is_state('binary_sensor.your_car_doors_open', 'on') else 'Closed' }}
        🪟 Windows: {{ 'Open' if is_state('binary_sensor.your_car_windows_open', 'on') else 'Closed' }}
        ⛽ Fuel: {{ states('sensor.your_car_fuel_level') }}%
        📏 Range: {{ states('sensor.your_car_range', with_unit=True) }}
        📊 Avg MPG: {{ states('sensor.your_car_average_mpg') }}
        📍 Location: {{ states('device_tracker.your_car_location') }}
mode: single
```

### Voice assistant prompt to lock unlocked vehicle

Use Home Assistant Voice PE (Assist) to ask the user if they want to lock the car when it's been unlocked for 5 minutes:

```yaml
- alias: Subaru voice lock reminder
  description: Ask user via voice assistant to lock the car if unlocked for 5 minutes
  triggers:
    - trigger: state
      entity_id: lock.your_car_lock
      to: "unlocked"
      for: "00:05:00"
  conditions:
    # Only prompt when at home
    - condition: state
      entity_id: device_tracker.your_car_location
      state: "home"
  actions:
    - alias: "Ask user via Voice PE"
      action: assist_satellite.ask_question
      target:
        entity_id: assist_satellite.home_assistant_voice_pe  # Replace with your Voice PE entity
      data:
        question: "Your Subaru has been unlocked for 5 minutes. Would you like me to lock it?"
        answers:
          - id: "yes"
            sentences:
              - "[yes] [please]"
              - "yeah"
              - "sure"
              - "lock it"
              - "go ahead"
          - id: "no"
            sentences:
              - "no [thanks]"
              - "nope"
              - "not now"
              - "leave it"
              - "nevermind"
              - "cancel"
      response_variable: answer
    - choose:
        - conditions:
            - condition: template
              value_template: "{{ answer.id == 'yes' }}"
          sequence:
            - action: lock.lock
              target:
                entity_id: lock.your_car_lock
            - action: assist_satellite.announce
              target:
                entity_id: assist_satellite.home_assistant_voice_pe
              data:
                message: "Done. Your Subaru is now locked."
            - action: notify.mobile_app_your_phone
              data:
                title: "🔒 Subaru Locked"
                message: "Your car was locked via voice command."
      default:
        - action: assist_satellite.announce
          target:
            entity_id: assist_satellite.home_assistant_voice_pe
          data:
            message: "OK, I'll leave it unlocked."
  mode: single
```

### Flash lights and honk when you can't find your car
```yaml
alias: Subaru find my car
description: Press a button in HA to flash lights and honk the horn to locate your car
triggers:
  - trigger: event
    event_type: mobile_app_notification_action
    event_data:
      action: FIND_SUBARU
actions:
  - action: button.press
    target:
      entity_id: button.your_car_horn_start
  - action: button.press
    target:
      entity_id: button.your_car_lights_start
  - delay: "00:00:05"
  - action: button.press
    target:
      entity_id: button.your_car_horn_stop
  - action: button.press
    target:
      entity_id: button.your_car_lights_stop
mode: single
```

### Enable valet mode when lending the car
```yaml
alias: Subaru valet mode on guest departure
description: Turn on valet mode when a guest borrows the car
triggers:
  - trigger: state
    entity_id: input_boolean.car_loaned_to_guest
    to: "on"
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.your_car_valet_mode
  - action: notify.mobile_app_your_phone
    data:
      title: "🚗 Valet Mode Active"
      message: "Valet mode has been activated on your Subaru."
mode: single
```

### Send destination to vehicle nav before leaving
```yaml
alias: Subaru send work address to nav
description: Send your work address to the vehicle navigation
triggers:
  - trigger: time
    at: "07:30:00"
conditions:
  - condition: state
    entity_id: person.your_name
    state: "home"
actions:
  - action: mysubaru.send_poi
    data:
      vin: "JF2ABCDE6L0000001"
      name: "Work"
      latitude: 37.7749
      longitude: -122.4194
      address: "123 Market St"
      city: "San Francisco"
      state: "CA"
mode: single
```

### Check for open recalls weekly
```yaml
alias: Subaru weekly recall check
description: Check for open recalls every Monday
triggers:
  - trigger: time
    at: "09:00:00"
conditions:
  - condition: time
    weekday:
      - mon
actions:
  - action: mysubaru.get_recalls
    data:
      vin: "JF2ABCDE6L0000001"
```

Listen for the result event:

```yaml
alias: Notify on open recalls
triggers:
  - trigger: event
    event_type: mysubaru_recalls
actions:
  - condition: template
    value_template: "{{ trigger.event.data.recalls | default([], true) | selectattr('status', 'eq', 'OPEN') | list | length > 0 }}"
  - action: notify.mobile_app_your_phone
    data:
      title: "🔧 Subaru Recall Notice"
      message: "{{ trigger.event.data.recalls | selectattr('status', 'eq', 'OPEN') | list | length }} open recall(s) found for your vehicle."
```

## Is the data current?

MySubaru only stores what the vehicle last sent, and the vehicle doesn't send its
state every time it is locked or unlocked. The `timestamp` attribute is when the
app fetched the data; the `Last Reported` sensor and the `reported_at` attribute
are when the vehicle sent it (app version 1.3.0 or newer).

Press **Update Location** to make the vehicle send its current state, including
the locks. This wakes up the vehicle and uses its battery, so avoid doing it often.
The app also does it at its `location_poll_interval_seconds`.

The lock is only shown as locked if all doors and the tailgate are. The
`door_*` attributes tell which one is unlocked.

If the app can't be reached for more than a minute, the entities become unavailable
until it is back. A short interruption, such as an app update, doesn't affect them.

## Notes
- If `api_token` is set in the app, enter the same token when you add the integration, or later with **Reconfigure**.
- A command that the vehicle rejects or doesn't confirm fails with an error. An automation stops there unless the action has `continue_on_error: true`.
- Your MySubaru credentials are stored in Home Assistant and sent to the app, which stores them too.
- Entities are created dynamically as vehicles are discovered from the websocket stream.
- Reconnects automatically every 10 seconds on connection failure.

## License

[MIT](LICENSE)
