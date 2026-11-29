=== Story: Push notifications for orders ===

Title: As a customer, I want push notifications when my order status changes
ID: PROJ-456
Sprint: 2026-S28
Estimate: 5 points
Priority: High
Owner: alice@company.com

Story:
  As a mobile app customer
  I want to receive push notifications when my order status changes
  So I can track my order without opening the app

Acceptance Criteria:
  Given I have an order in progress
  When the status changes to "shipped"
  Then I receive a push notification with the new status and tracking number

  Given I have an order in progress
  When the status changes to "delivered"
  Then I receive a push notification and a confirmation email

  Given I have push notifications disabled
  When my order status changes
  Then I do not receive push notifications but I do receive an email

  Given the app is in the foreground
  When a push notification arrives
  Then an in-app banner is shown instead of a system notification

Technical Notes:
  - Use Firebase Cloud Messaging (FCM) for Android
  - Use APNs for iOS
  - Create notification_log table for audit
  - Rate limit: max 1 notification per order per status change
  - Tracking number comes from carrier API

Dependencies:
  - Carrier API integration (PROJ-450)
  - FCM setup (ops task)
  - APNs setup (ops task)

Risks:
  - APNs may have high latency during peak hours
  - FCM tokens can expire; handle re-registration
  - Duplicate notifications if carrier webhook is resent

Definition of Done:
  [ ] Code reviewed and approved
  [ ] Unit and integration tests pass
  [ ] E2E tests pass in staging
  [ ] API documentation updated
  [ ] Monitoring and alerts configured
  [ ] Deployed to production
