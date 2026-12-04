# Cookie policy

EduBridge AI uses a short-lived HttpOnly `edubridge_access` cookie for authentication and a separate `edubridge_csrf` cookie for CSRF protection. Both use `SameSite=Lax`; production deployments must set `COOKIE_SECURE=true` and serve the site over HTTPS.

Essential cookies cannot be disabled while signed in. Functional, analytics and marketing preferences default to off and are stored in the user's account with policy version and update time. The current implementation does not load analytics or advertising trackers.

Users can update or withdraw optional preferences through the in-app privacy control. This is a technical policy description, not legal advice; review it for the actual deployment and applicable jurisdictions.
