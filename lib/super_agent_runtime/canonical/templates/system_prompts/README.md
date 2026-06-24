# System Prompts Directory

This directory contains only the unified prompt files required for dynamic, schema-driven conversational orchestration.

## Active Prompt Files
- conversational_orchestration.j2: Handles all slot-filling, extraction, and next-question logic for any domain.
- response_formatter.j2: Formats orchestration results into user-friendly responses.
- welcome_message.j2: Renders the initial welcome message.

## Deprecated/Removed
- slot_extract.j2 (remove)
- slot_question.j2 (remove)
- travel_booking_converter.j2 (remove)

> Only keep the above three prompt files for a fully generic, dynamic orchestration chatbot.
