# Duroosy Home Assistant Integration

Adds your Duroosy lesson schedule as sensors in Home Assistant, so you can build automations like "announce 15 minutes before a lesson starts."

## Installation

1. In HACS → Custom Repositories, add `Muji86/duroosy-ha` as an **Integration**
2. Search for "Duroosy" and install
3. Restart Home Assistant
4. Go to **Settings → Devices & Services → Add Integration** → search "Duroosy"
5. Paste your API key from the Duroosy app (**Profile → Home Assistant → Generate API Key**)

## Sensors

| Entity | Description |
|--------|-------------|
| `sensor.duroosy_next_lesson_title` | Title of the next upcoming lesson |
| `sensor.duroosy_next_lesson_start` | Start time (timestamp) of the next lesson |
| `sensor.duroosy_next_lesson_students` | Student name(s) for the next lesson |
| `sensor.duroosy_next_lesson_minutes_until_start` | Minutes until next lesson starts |
| `sensor.duroosy_today_schedule` | Number of lessons today; full schedule in attributes |
| `binary_sensor.duroosy_lesson_in_progress` | `on` from a lesson's start until 10 minutes after it ends |

The `next_lesson_*` sensors always mean the next lesson that has **not started yet**; they move on
to the following lesson the moment one starts.

A lesson stays in `sensor.duroosy_today_schedule`'s `lessons` attribute until 10 minutes after it
ends. Each item has `lesson_title`, `start_time`, `end_time`, `duration_minutes`, `student_names`,
`student_names_ar`, `minutes_until_start` (0 once started) and `in_progress` (`true` from start
until end + 10 min).

`binary_sensor.duroosy_lesson_in_progress` switches on and off at exactly those times by itself (it
does not wait for the next poll). While on, its attributes are `lesson_title`, `student_names`,
`student_names_ar`, `start_time`, `end_time`, `duration_minutes` and `on_until`; it always has
`lesson_count` and `buffer_minutes`. If two lessons overlap, `student_names` lists everyone in a
lesson. Started lessons are saved to Home Assistant storage, so a restart mid-lesson keeps them.

The 10-minute buffer is `LESSON_END_BUFFER_MINUTES` in `custom_components/duroosy/const.py`.

Example: keep a speaker quiet during lessons with the condition
`{{ is_state('binary_sensor.duroosy_lesson_in_progress', 'off') }}`.

## Example Automation

Announce 15 minutes before a lesson:

```yaml
automation:
  - alias: "Lesson starting soon"
    trigger:
      - platform: numeric_state
        entity_id: sensor.duroosy_next_lesson_minutes_until_start
        below: 16
        above: 14
    action:
      - service: tts.speak
        target:
          entity_id: tts.home_assistant_cloud
        data:
          message: >
            {{ state_attr('sensor.duroosy_next_lesson_minutes_until_start', 'student_names') }}'s
            {{ states('sensor.duroosy_next_lesson_title') }} lesson starts in 15 minutes.
          media_player_entity_id: media_player.living_room_speaker
```
