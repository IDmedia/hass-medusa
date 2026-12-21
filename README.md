Medusa Upcoming TV Shows
============
A Home Assistant sensor that pulls the latest upcoming TV shows from Medusa. This is a fork of Youdroid's [SickChill Wanted Tv Shows](https://github.com/youdroid/home-assistant-sickchill) with a few fixes such as compability with the awesome [Flex Table](https://github.com/custom-cards/flex-table-card) and better airdate handling. The sensor should work with any Sick* fork (SickChill, SickRage, etc.).

## Installation using HACS (Recommended)
1. Navigate to HACS and add a custom repository  
    **URL:** https://github.com/IDmedia/hass-medusa  
    **Category:** Integration
2. Install module as usual
3. Restart Home Assistant

## Configuration
Go to **Settings > Devices & services > Add integration** and pick **Medusa**. Enter:

| Field | Default | Description
| --- | --- | ---
| Host | localhost | The host Medusa runs on.
| Port | 8081 | The port Medusa runs on.
| Uses HTTPS | off | Turn on if Medusa is served over HTTPS.
| Web root | | Only if you changed `web_root` in Medusa's config.ini (for example `/medusa`).
| API key | | Medusa: Config > General > Interface > API Key > Generate.

Click **Configure** on the integration to sort the shows by name or air date. Use **Reconfigure** to change the connection later. If Medusa rejects the API key, Home Assistant asks for a new one.

The sensor (`sensor.medusa`) works with the [Upcoming Media Card](https://github.com/custom-cards/upcoming-media-card) and [Flex Table](https://github.com/custom-cards/flex-table-card). Images are stored in `www/custom-lovelace/medusa/images/`. The sensor updates every 10 minutes.

## Migrating from YAML
You don't need to do anything right away. On the next restart, your `sensor: - platform: medusa` setup is imported into the UI. The sensor keeps its entity id (`sensor.<name>`), and images stay in the same folder (`www/custom-lovelace/<name>/images/`), so your cards keep working. Then remove the YAML entry and restart to clear the repair notice.

## Example
![Screenshot](screenshot.png "Screenshot")  
Add the following to your `lovelace.yaml`:
```
- type: 'custom:flex-table-card'
  title: Upcoming TV Shows
  clickable: false
  max_rows: 5
  strict: true
  entities:
    include: sensor.medusa
  columns:
    - data: data
      name: ' '
      modify: >-
        x.poster ? '<img src="' + x.poster + '" height="100">' : 
                   '<img src="https://via.placeholder.com/68x100/?text=No%20poster" height="100">';
    - data: data
      name: ' '
      modify: >-
        const hourDiff = (Date.parse(x.airdate) - Date.now());
        const secDiff = hourDiff / 1000;
        const minDiff = hourDiff / 60 / 1000;
        const hDiff = hourDiff / 3600 / 1000;
        const dDiff = hourDiff / 3600 / 1000 / 24;
        const days = Math.floor(dDiff);
        const hours = Math.floor(hDiff - (days * 24));
        const minutes = Math.floor(minDiff - 60 * Math.floor(hDiff));
        const tdays = (Math.abs(days) > 1) ? days + " days " : ((Math.abs(days) == 1) ? days + " day " : "");
        const thours = (Math.abs(hours) > 1) ? hours + " hours " : ((Math.abs(hours) == 1) ? hours + " hour " : "");
        const tminutes = (Math.abs(minutes) > 1) ? minutes + " minutes " : ((Math.abs(minutes) == 1) ? minutes + " minute " : "");
        const episodeNumber = x.number ? x.number : '';
        const episodeTitle = x.episode ? x.episode : '';
        const title = x.title ? x.title : '';
        const subTitle = [episodeNumber, episodeTitle].filter(Boolean).join(" - ");
        const timeLeft = (hourDiff > 0) ? tdays + thours + tminutes : '<span style="color:red;font-weight:bold;">Not downloaded yet</span>';
        
        if (title) {
          "<b>" + title + "</b><br />" + 
          subTitle + "<br />" +
          timeLeft
        } else {
          null;
        }
```
