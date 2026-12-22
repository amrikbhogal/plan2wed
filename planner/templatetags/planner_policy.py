"""Structure plain-text policy content without accepting HTML."""
import re

from django import template

register = template.Library()

# Recognise section titles already stored before heading markers were supported.
EXISTING_HEADINGS = frozenset(('Who looks after your information', 'Our privacy promise', 'What we collect and where it comes from', 'Why we use it and our lawful bases', 'Who can receive information', 'Security and your responsibilities', 'Membership responsibilities and acceptable use', 'Professional planners and data processing agreements', 'Hosting, email and other service providers', 'Security, privacy requests and incidents', 'How long information is kept', 'Your rights and complaints', 'Cookies and marketing', 'Changes to this policy'))


@register.filter
def policy_blocks(content):
    blocks = []
    for paragraph in re.split(r"\n\s*\n", content.replace("\r\n", "\n")):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        marked_heading = paragraph.startswith("## ") and "\n" not in paragraph
        blocks.append({
            "heading": marked_heading or paragraph in EXISTING_HEADINGS,
            "text": paragraph[3:].strip() if marked_heading else paragraph,
        })
    return blocks
