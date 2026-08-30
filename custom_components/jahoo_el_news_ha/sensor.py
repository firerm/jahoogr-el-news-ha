"""Support for Jahoo EL news HA RSS feed."""
from __future__ import annotations

import re
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN, DEFAULT_ICON_URL
from .coordinator import RssCoordinator

async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Jahoo EL news HA sensor."""
    coordinator: RssCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([RssSensor(coordinator, entry)], True)


class RssSensor(CoordinatorEntity, SensorEntity):
    """Representation of a RSS sensor."""
    
    _attr_has_entity_name = True
    _attr_icon = "mdi:rss"

    def __init__(self, coordinator: RssCoordinator, entry: ConfigEntry):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_rss"
        self._attr_name = "News"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Jahoo HA Generator",
            model="RSS Reader",
            configuration_url=coordinator.url,
        )

    @property
    def native_value(self) -> str:
        """Return the state of the sensor (title of article)."""
        entry = self.coordinator.data
        if not entry:
            return "No Data"
        return entry.get('title', 'Unknown')[:255]

    @property
    def extra_state_attributes(self) -> dict:
        """Return specific attributes for the current article."""
        entry = self.coordinator.data
        if not entry:
            return {}
        
        # Helper to strip HTML
        def clean_html(raw_html):
            if not raw_html: return ""
            clean = re.sub('<[^<]+?>', '', raw_html)
            # Remove common boilerplate
            clean = clean.split("Το άρθρο")[0].split("The article")[0]
            clean = clean.replace("[Διαβάστε περισσότερα]", "").replace("[Read more]", "")
            return clean.strip()

        # Extract Description
        raw_desc = entry.get('summary', '') or entry.get('description', '')
        description = clean_html(raw_desc)
        
        # Truncate to 100 characters
        if len(description) > 100:
            description = description[:100] + "..."
            
        # Add "more" link
        article_link = entry.get('link', '')
        if article_link:
             description += f" <a href='{article_link}'>more</a>"

        # Extract Image
        image_url = None
        
        # 1. Structured media
        if 'media_content' in entry and entry['media_content']:
            image_url = entry['media_content'][0].get('url')
        elif 'enclosures' in entry and entry['enclosures']:
            image_url = entry['enclosures'][0].get('href')
        
        # 2. Regex fallbacks for IMG tags in description
        if not image_url:
            img_match = re.search(r'''<img[^>]+src=["']([^"']+)["']''', raw_desc)
            if img_match:
                image_url = img_match.group(1)

        # 3. Regex fallback for IMG tags in content:encoded / full content
        if not image_url:
            for content in entry.get('content') or []:
                if not isinstance(content, dict):
                    continue
                content_html = content.get('value') or ''
                img_match = re.search(r'''<img[^>]+src=["']([^"']+)["']''', content_html)
                if img_match:
                    image_url = img_match.group(1)
                    break

        # Fallback to the GitHub logo if no image found in article
        final_image_url = image_url if image_url else DEFAULT_ICON_URL

        return {
            'full_title': entry.get('title', ''),
            'description': description,
            'link': article_link,
            'published': entry.get('published', ''),
            'article_index': self.coordinator.current_index + 1,
            'total_articles': len(self.coordinator.feed_entries),
            'image_url': final_image_url
        }

    @property
    def entity_picture(self) -> str | None:
        """Return the image of the current article as the entity picture."""
        return self.extra_state_attributes.get('image_url')
