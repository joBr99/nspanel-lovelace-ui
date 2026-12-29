import libs.home_assistant
from libs.light_temperature import slider_to_kelvin
from libs.brightness import scheduled_brightness
import logging
import time
from datetime import datetime
from libs.helper import pos_to_color, scale

def sun_events():
    """Next sunrise/sunset from Home Assistant's sun.sun, for brightness schedules."""
    attributes = (libs.home_assistant.get_entity_data("sun.sun") or {}).get("attributes") or {}
    events = {}
    for event, attribute in (("sunrise", "next_rising"), ("sunset", "next_setting")):
        try:
            events[event] = datetime.fromisoformat(attributes[attribute])
        except (KeyError, TypeError, ValueError):
            pass
    return events

def wait_for_ha_cache():
    mustend = time.time() + 5
    while time.time() < mustend:
        if len(libs.home_assistant.home_assistant_entity_state_cache) == 0:
            time.sleep(0.1)
    if len(libs.home_assistant.home_assistant_entity_state_cache) == 0:
        logging.warning("Home Assistant entity cache is still empty after waiting 5 seconds")
    time.sleep(1)

def calculate_dim_values(sleepTracking, sleepTrackingZones, sleepBrightness, screenBrightness, sleepOverride, return_involved_entities=False, timezone="Europe/Berlin", now=None):
    dimmode = 10
    dimValueNormal = 100
    involved_entities = []

    if sleepBrightness is not None:
        if isinstance(sleepBrightness, int):
            dimmode = sleepBrightness
        elif isinstance(sleepBrightness, list):
            dimmode = scheduled_brightness(sleepBrightness, timezone, now, sun_events(), default=dimmode)
        #elif sleepBrightness.startswith("ha:"):
        #    time.sleep(1)
        #    dimmode = int(float(libs.home_assistant.get_template(sleepBrightness)[3:]))
        #    involved_entities.extend(libs.home_assistant.get_template_listener_entities(sleepBrightness))
        elif isinstance(sleepBrightness, str):
            involved_entities.append(sleepBrightness)
            try:
                dimmode = int(float((libs.home_assistant.get_entity_data(sleepBrightness) or {}).get('state', 10)))
            except (TypeError, ValueError, OverflowError):
                logging.exception("sleepBrightness entity '%s' has an invalid state value", sleepBrightness)

    if screenBrightness is not None:
        if isinstance(screenBrightness, int):
            dimValueNormal = screenBrightness
        elif isinstance(screenBrightness, list):
            dimValueNormal = scheduled_brightness(screenBrightness, timezone, now, sun_events(), default=dimValueNormal)
        #elif screenBrightness.startswith("ha:"):
        #    time.sleep(1)
        #    dimValueNormal = int(float(libs.home_assistant.get_template(screenBrightness)[3:]))
        #    involved_entities.extend(libs.home_assistant.get_template_listener_entities(screenBrightness))
        elif isinstance(screenBrightness, str):
            involved_entities.append(screenBrightness)
            try:
                dimValueNormal = int(float((libs.home_assistant.get_entity_data(screenBrightness) or {}).get('state', 100)))
            except (TypeError, ValueError, OverflowError):
                logging.exception("screenBrightness entity '%s' has an invalid state value", screenBrightness)
    # force sleep brightness to zero in case sleepTracking is active
    if sleepTracking:
        if libs.home_assistant.is_existent(sleepTracking):
            involved_entities.append(sleepTracking)
            state = libs.home_assistant.get_entity_data(sleepTracking).get('state', '')
            if state in sleepTrackingZones:
                logging.info("sleepTracking active forcing brightnesss to 0")
                dimmode = 0

    # overwrite everything with sleepOverwrite
    if sleepOverride and isinstance(sleepOverride, dict) and sleepOverride.get("entity") and sleepOverride.get("brightness") is not None:
        entity = sleepOverride.get("entity")
        if libs.home_assistant.is_existent(entity):
            involved_entities.append(entity)
            state = libs.home_assistant.get_entity_data(entity).get('state', '')
            if state in ["on", "true", "home"]:
                dimmode = sleepOverride.get("brightness")

    if return_involved_entities:
        return involved_entities
    else:
        return max(0, min(100, dimmode)), max(0, min(100, dimValueNormal))

def handle_buttons(entity_id, btype, value, entity_config=None, action_context=None):
    action_context = action_context or {}
    match btype:
        case 'button':
            button_press(entity_id, value, entity_config=entity_config, action_context=action_context)
        case 'OnOff':
            on_off(entity_id, value, action_context=action_context)
        case 'number-set':
            if entity_id.startswith('fan'):
                attr = libs.home_assistant.get_entity_data(entity_id).get('attributes', [])
                value = float(value) * float(attr.get('percentage_step', 0))
                service = "set_percentage"
                service_data = {
                    "percentage": int(value)
                }
            else:
                service = "set_value"
                service_data = {
                    "value": int(value)
                }
            call_ha_service(entity_id, service, service_data=service_data, action_context=action_context)
        case 'up' | 'stop' | 'down' | 'tiltOpen' | 'tiltStop' | 'tiltClose' | 'media-next' | 'media-back' | 'media-pause' | 'timer-cancel' | 'timer-pause' | 'timer-finish':
            action_service_mapping = {
                'up': 'open_cover',
                'stop': 'stop_cover',
                'down': 'close_cover',
                'tiltOpen': 'open_cover_tilt',
                'tiltStop': 'stop_cover_tilt',
                'tiltClose': 'close_cover_tilt',
                'media-next': 'media_next_track',
                'media-back': 'media_previous_track',
                'media-pause': 'media_play_pause',
                'timer-cancel': 'cancel',
                'timer-pause': 'pause',
                'timer-finish': 'finish',
            }
            service = action_service_mapping[btype]
            call_ha_service(entity_id, service, action_context=action_context)
        case 'timer-start':
            if value:
                service_data = {
                    "duration": value
                }
                call_ha_service(entity_id, "start", service_data=service_data, action_context=action_context)
            else:
                call_ha_service(entity_id, "start", action_context=action_context)
        case 'positionSlider':
            service_data = {
                "position": int(value)
            }
            call_ha_service(entity_id, "set_cover_position", service_data=service_data, action_context=action_context)
        case 'tiltSlider':
            service_data = {
                "tilt_position": int(value)
            }
            call_ha_service(entity_id, "set_cover_tilt_position", service_data=service_data, action_context=action_context)
        case 'media-OnOff':
            state = libs.home_assistant.get_entity_data(entity_id).get('state', '')
            if state == "off":
                call_ha_service(entity_id, "turn_on", action_context=action_context)
            else:
                call_ha_service(entity_id, "turn_off", action_context=action_context)
        case 'media-shuffle':
            suffle = libs.home_assistant.get_entity_data(entity_id).get('attributes', []).get('shuffle')
            service_data = {
                "shuffle": not suffle
            }
            call_ha_service(entity_id, "shuffle_set", service_data=service_data, action_context=action_context)
        case 'volumeSlider':
            pos = int(value)
            # HA wants to have this value between 0 and 1 as float
            pos = pos/100
            service_data = {
                "volume_level": pos
            }
            call_ha_service(entity_id, "volume_set", service_data=service_data, action_context=action_context)
        case 'speaker-sel':
            service_data = {
                "volume_level": value
            }
            call_ha_service(entity_id, "select_source", service_data=service_data, action_context=action_context)
        # for light detail page
        case 'brightnessSlider':
            # scale 0-100 to ha brightness range
            brightness = int(scale(int(value), (0, 100), (0,255)))
            service_data = {
                "brightness": brightness
            }
            call_ha_service(entity_id, "turn_on", service_data=service_data, action_context=action_context)
        case 'colorTempSlider':
            data = libs.home_assistant.get_entity_data(entity_id) or {}
            color_val = slider_to_kelvin(value, data.get('attributes') or {})
            if color_val is None:
                logging.warning("Cannot change color temperature for %s: invalid slider value or missing light temperature limits", entity_id)
                return
            call_ha_service(entity_id, "turn_on", service_data={"color_temp_kelvin": color_val}, action_context=action_context)
        case 'colorWheel':
            value = value.split('|')
            color = pos_to_color(int(value[0]), int(value[1]), int(value[2]))
            service_data = {
                "rgb_color": color
            }
            call_ha_service(entity_id, "turn_on", service_data=service_data, action_context=action_context)
        case 'disarm' | 'arm_home' | 'arm_away' | 'arm_night' | 'arm_vacation':
            service_data = {
                "code": value
            }
            call_ha_service(entity_id, f"alarm_{btype}", service_data=service_data, action_context=action_context)
        case 'mode-preset_modes' | 'mode-swing_modes' | 'mode-fan_modes':
            attr = libs.home_assistant.get_entity_data(entity_id).get('attributes', [])
            mapping = {
                'mode-preset_modes': 'preset_modes',
                'mode-swing_modes': 'swing_modes',
                'mode-fan_modes': 'fan_modes'
            }
            if btype in mapping:
                modes = attr.get(mapping[btype], [])
                if modes:
                    mode = modes[int(value)]
                    service_data = {
                        mapping[btype][:-1]: mode
                    }
                    call_ha_service(entity_id, f"set_{mapping[btype][:-1]}", service_data=service_data, action_context=action_context)
        case 'mode-input_select' | 'mode-select':
            options = libs.home_assistant.get_entity_data(entity_id).get('attributes', []).get("options", [])
            if options:
                option = options[int(value)]
                service_data = {
                    "option": option
                }
                call_ha_service(entity_id, "select_option", service_data=service_data, action_context=action_context)
        case 'mode-media_player':
            options = libs.home_assistant.get_entity_data(entity_id).get('attributes', []).get("source_list", [])
            if options:
                option = options[int(value)]
                service_data = {
                    "source": option
                }
                call_ha_service(entity_id, "select_source", service_data=service_data, action_context=action_context)
        case 'mode-light':
            options = entity_config.get("effectList", libs.home_assistant.get_entity_data(entity_id).get('attributes', []).get("effect_list", []))
            if options:
                option = options[int(value)]
                service_data = {
                    "effect": option
                }
                call_ha_service(entity_id, "turn_on", service_data=service_data, action_context=action_context)
        case 'tempUpd':
            temp = int(value)/10
            service_data = {
                "temperature": temp
            }
            call_ha_service(entity_id, "set_temperature", service_data=service_data, action_context=action_context)
        case 'tempUpdHighLow':
            value = value.split("|")
            temp_high = int(value[0])/10
            temp_low = int(value[1])/10
            service_data = {
                "target_temp_high": temp_high,
                "target_temp_low": temp_low,
            }
            call_ha_service(entity_id, "set_temperature", service_data=service_data, action_context=action_context)
        case 'hvac_action':
            service_data = {
                "hvac_mode": value
            }
            call_ha_service(entity_id, "set_hvac_mode", service_data=service_data, action_context=action_context)
        case _:
           logging.error("Not implemented: %s", btype)

def call_ha_service(entity_id, service, service_data=None, action_context=None, domain=None):
    if service_data is None:
        service_data = {}
    action_context = action_context or {}
    ok = libs.home_assistant.call_service(
        # An explicit domain means a service.* button: not a target, its data names one.
        entity_name=None if domain else entity_id,
        domain=domain or entity_id.split(".")[0],
        service=service,
        service_data=service_data
    )
    if ok:
        logging.info(
            "Panel action forwarded to Home Assistant: panel='%s', action='%s', value='%s', entity='%s', service='%s', data=%s",
            action_context.get("panel", "unknown"),
            action_context.get("btype", "unknown"),
            action_context.get("value"),
            entity_id,
            service,
            service_data,
        )
    if not ok:
        logging.error(
            "Home Assistant service call failed: entity='%s', service='%s', data=%s",
            entity_id,
            service,
            service_data,
        )

def button_press(entity_id, value, entity_config=None, action_context=None):
    etype = entity_id.split(".")[0]
    match etype:
        case 'service':
            # AppDaemon-style service.<domain>.<service> button. Only a configured card entry
            # (resolved from its iid) may call it, so raw MQTT cannot invoke arbitrary actions.
            parts = entity_id.split(".")
            entity_config = entity_config or {}
            data = entity_config.get("data") or {}
            if len(parts) != 3 or entity_config.get("entity") != entity_id or not isinstance(data, dict):
                logging.error("Service button '%s' must be a configured service.<domain>.<service> entity with mapping data", entity_id)
                return
            call_ha_service(entity_id, parts[2], service_data=data, action_context=action_context, domain=parts[1])
        case 'scene' | 'script':
            call_ha_service(entity_id, "turn_on", action_context=action_context)
        case 'light' | 'switch' | 'input_boolean' | 'automation' | 'fan' | 'cover':
            call_ha_service(entity_id, "toggle", action_context=action_context)
        case 'lock':
            state = libs.home_assistant.get_entity_data(entity_id).get('state', '')
            if state == "locked":
                call_ha_service(entity_id, "unlock", action_context=action_context)
            else:
                call_ha_service(entity_id, "lock", action_context=action_context)
        case 'button' | 'input_button':
            call_ha_service(entity_id, "press", action_context=action_context)
        case 'input_select' | 'select':
            call_ha_service(entity_id, "select_next", action_context=action_context)
        case 'vacuum':
            state = libs.home_assistant.get_entity_data(entity_id).get('state', '')
            if state == "docked":
                call_ha_service(entity_id, "start", action_context=action_context)
            else:
                call_ha_service(entity_id, "return_to_base", action_context=action_context)
        case _:
            logging.error("buttonpress for entity type %s not implemented", etype)

def on_off(entity_id, value, action_context=None):
    etype = entity_id.split(".")[0]
    match etype:
        case 'light' | 'switch' | 'input_boolean' | 'automation' | 'fan':
            service = "turn_off"
            if value == "1":
                service = "turn_on"
            call_ha_service(entity_id, service, action_context=action_context)
        case _:
            logging.error(
                "Control action on_off not implemented for %s", entity_id)
