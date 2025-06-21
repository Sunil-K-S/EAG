from typing import Dict, Any
import json
from pathlib import Path
import difflib
import re

class PersonalInfo:
    def __init__(self, info_file: str = "personal_info.json"):
        self.info_file = Path(info_file)
        self.info = self._load_info()

    def _load_info(self) -> Dict[str, Any]:
        """Load personal info from file or create default if not exists."""
        if self.info_file.exists():
            with open(self.info_file, 'r') as f:
                return json.load(f)
        else:
            # Default info structure
            default_info = {
                "personal": {
                    "first_name": "John",
                    "last_name": "Doe",
                    "full_name": "John Doe",
                    "email": "john.doe@example.com",
                    "phone": "+1-234-567-8900",
                    "address": {
                        "street": "123 Main St",
                        "city": "Anytown",
                        "state": "CA",
                        "zip": "12345",
                        "country": "USA"
                    }
                },
                "professional": {
                    "company": "Example Corp",
                    "job_title": "Software Engineer",
                    "department": "Engineering",
                    "work_email": "john.doe@example.com",
                    "work_phone": "+1-234-567-8901"
                },
                "preferences": {
                    "language": "English",
                    "timezone": "UTC-8",
                    "date_format": "MM/DD/YYYY"
                }
            }
            # Save default info
            self.save_info(default_info)
            return default_info

    def save_info(self, info: Dict[str, Any]) -> None:
        """Save personal info to file."""
        with open(self.info_file, 'w') as f:
            json.dump(info, f, indent=2)
        self.info = info

    def get_info(self, category: str = None) -> Dict[str, Any]:
        """Get personal info, optionally filtered by category."""
        if category:
            return self.info.get(category, {})
        return self.info

    def update_info(self, category: str, updates: Dict[str, Any]) -> None:
        """Update personal info for a specific category."""
        if category not in self.info:
            self.info[category] = {}
        self.info[category].update(updates)
        self.save_info(self.info)

    def get_field_value(self, field_name: str) -> Any:
        """Get value for a specific field, searching across all categories."""
        field_name = field_name.lower()
        
        # Common field mappings
        field_mappings = {
            "name": "full_name",
            "first": "first_name",
            "last": "last_name",
            "email": "email",
            "phone": "phone",
            "address": "address.street",
            "city": "address.city",
            "state": "address.state",
            "zip": "address.zip",
            "country": "address.country",
            "company": "company",
            "job": "job_title",
            "department": "department"
        }
        
        # Check if field has a mapping
        if field_name in field_mappings:
            field_path = field_mappings[field_name].split('.')
            value = self.info
            for part in field_path:
                value = value.get(part, {})
            return value if isinstance(value, str) else None
        
        # Search across all categories
        for category in self.info.values():
            if isinstance(category, dict):
                for key, value in category.items():
                    if field_name in key.lower():
                        return value
        
        return None

    def get_form_data(self, form_fields: list) -> Dict[str, Any]:
        """Get values for a list of form fields."""
        form_data = {}
        for field in form_fields:
            value = self.get_field_value(field)
            if value:
                form_data[field] = value
        return form_data

    def match_field(self, field_label: str) -> tuple[str, float]:
        """Dynamically match a field label/name to the best key in personal info using fuzzy matching. Returns (value, score)."""
        # Normalize label: remove anything in parentheses and common prefixes
        field_label = (field_label or "").lower()
        field_label = re.sub(r"\(.*?\)", "", field_label)
        for prefix in ["your ", "please enter ", "enter ", "type your ", "type "]:
            if field_label.startswith(prefix):
                field_label = field_label[len(prefix):]
        field_label = field_label.replace("_", " ").strip()

        # Manual mapping for common fields
        manual_map = {
            "first name": "personal.first_name",
            "last name": "personal.last_name",
            "email": "personal.email",
            "email address": "personal.email",
            "comment": "preferences.comment",
            "address": "personal.address.street",
            "city": "personal.address.city",
            "state": "personal.address.state",
            "zip": "personal.address.zip",
            "country": "personal.address.country",
        }
        for key, info_key in manual_map.items():
            if key in field_label:
                value = self.info
                for part in info_key.split('.'):
                    value = value.get(part, {})
                return (value if isinstance(value, str) else "Sample Value", 1.0)

        # Fuzzy matching fallback
        all_keys = []
        def collect_keys(d, prefix=""):
            for k, v in d.items():
                if isinstance(v, dict):
                    collect_keys(v, prefix + k + ".")
                else:
                    all_keys.append((prefix + k, v))
        collect_keys(self.info)
        best_key = None
        best_score = 0
        for key, value in all_keys:
            score = difflib.SequenceMatcher(None, field_label, key.replace('_', ' ')).ratio()
            if score > best_score:
                best_score = score
                best_key = key
        print(f"[PersonalInfo.match_field] label='{field_label}' best_key='{best_key}' score={best_score}")
        if best_score > 0.0:
            for key, value in all_keys:
                if key == best_key:
                    return (value, best_score)
        return ("Sample Value", 0.0) 