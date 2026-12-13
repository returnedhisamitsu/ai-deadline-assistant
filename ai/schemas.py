ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {
            "type": "string",
            "enum": ["analysis_ready"]
        },
        "summary": {
            "type": "string"
        },
        "difficulty": {
            "type": "string",
            "enum": ["easy", "medium", "hard"]
        },
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string"
                    },
                    "title": {
                        "type": "string"
                    },
                    "description": {
                        "type": "string"
                    },
                    "estimated_minutes": {
                        "type": "integer",
                        "minimum": 1
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high"]
                    },
                    "order": {
                        "type": "integer"
                    },
                    "depends_on": {
                        "type": "array",
                        "items": {
                            "type": "string"
                        }
                    }
                },
                "required": [
                    "key",
                    "title",
                    "description",
                    "estimated_minutes",
                    "priority",
                    "order",
                    "depends_on"
                ],
                "additionalProperties": False
            }
        }
    },
    "required": [
        "status",
        "summary",
        "difficulty",
        "tasks"
    ],
    "additionalProperties": False
}


CONVERSATION_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {
            "type": "string",
            "enum": [
                "need_info",
                "ready_for_confirmation"
            ]
        },
        "message": {
            "type": "string"
        },
        "field": {
            "type": ["string", "null"],
            "enum": [
                "title",
                "description",
                "domain",
                "deadline",
                "daily_available_minutes",
                "available_weekdays",
                "experience_level",
                "skills",
                "notes",
                None
            ]
        },
        "collected_data": {
            "type": "object",
            "properties": {
                "title": {
                    "type": ["string", "null"]
                },
                "description": {
                    "type": ["string", "null"]
                },
                "domain": {
                    "type": ["string", "null"],
                    "enum": [
                        "education",
                        "programming",
                        "work",
                        "personal",
                        "other",
                        None
                    ]
                },
                "deadline": {
                    "type": ["string", "null"]
                },
                "daily_available_minutes": {
                    "type": ["integer", "null"],
                    "minimum": 1
                },
                "available_weekdays": {
                    "type": ["array", "null"],
                    "items": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 7
                    }
                },
                "user_context": {
                    "type": "object",
                    "properties": {
                        "experience_level": {
                            "type": ["string", "null"]
                        },
                        "skills": {
                            "type": ["array", "null"],
                            "items": {
                                "type": "string"
                            }
                        },
                        "notes": {
                            "type": ["string", "null"]
                        }
                    },
                    "required": [
                        "experience_level",
                        "skills",
                        "notes"
                    ],
                    "additionalProperties": False
                }
            },
            "required": [
                "title",
                "description",
                "domain",
                "deadline",
                "daily_available_minutes",
                "available_weekdays",
                "user_context"
            ],
            "additionalProperties": False
        }
    },
    "required": [
        "status",
        "message",
        "field",
        "collected_data"
    ],
    "additionalProperties": False
}
