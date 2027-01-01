# User Story: Notifications

## Story

As a user,
I want the system to use Firebase Cloud Messaging and create a notification_log table,
so that notifications work.

## Acceptance Criteria

- Implement FCM.
- Add database migration.
- Update API.
- It works correctly.

## Technical Notes

- Use Firebase Cloud Messaging for Android.
- Create notification_log table.
- Retry webhook processing with exponential backoff.
- Add endpoint `/internal/notifications/send`.

## Definition of Done

- [ ] Code reviewed.
- [ ] Tests pass.
- [ ] Deployed.
