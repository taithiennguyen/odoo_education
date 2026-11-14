
{
    "name": "Claude AI Developer",
    "version": "19.0.1.0.0",
    "category": "Technical",
    "summary": "AI Coding Assistant for Odoo Education",
    "description": """
        Claude AI Developer for Odoo Education.
        AI-powered coding assistant with approval workflow.
    """,
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/ir.model.access.csv",
        "views/claude_dashboard_views.xml",
        "views/claude_chat_action.xml",
        "views/claude_review_wizard_views.xml",
        "views/claude_change_request_views.xml",
        "views/claude_source_preview_views.xml",
        "views/claude_patch_review_wizard_views.xml",
        "views/claude_patch_views.xml",
    ],
    
"assets": {
    "web.assets_backend": [
        "erp_claude_developer/static/src/js/claude_chat.js",
        "erp_claude_developer/static/src/xml/claude_chat.xml",
        "erp_claude_developer/static/src/scss/claude_chat.scss",
    ],
},

    "installable": True,
    "application": True,
}
