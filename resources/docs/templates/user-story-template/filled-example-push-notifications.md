# User Story: Order status alerts

## Story

As a mobile app customer,
I want to know immediately when my order status changes,
so that I can track delivery without repeatedly opening the app.

## Acceptance Criteria

- Given a customer with an order in progress and notifications enabled, when the order status changes to shipped, then the customer receives a notification with the order number and new status.
- Given a customer with an order in progress and notifications enabled, when the order status changes to delivered, then the customer receives a notification with the order number and new status.
- Given a customer who has disabled order notifications, when the order status changes, then no order notification is sent.
- Given the same status change is received twice, when the second event is processed, then the customer does not receive a duplicate notification.

## Constraints and Non-Functional Notes

- A notification is sent within 30 seconds of the status change for 95% of events.
- Notifications expose only the order number and status; they do not expose the full delivery address or payment data.

## Out of Scope

- Email or SMS delivery.
- Notification quiet hours.
- Marketing or promotional notifications.

## Open Questions

- None.

## Readiness Check

- [x] The role is concrete enough to interview or observe.
- [x] The benefit explains why the outcome matters.
- [x] Every acceptance criterion can be verified without reading the implementation.
- [x] At least one negative, permission, failure, or boundary path is covered.
- [x] Scope exclusions are explicit.
- [x] The slice can ship user-visible or consumer-visible value without waiting for the rest of the epic.
- [x] Implementation choices are linked as notes, not embedded in the story statement.
