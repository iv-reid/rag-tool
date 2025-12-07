
# This file was added to address the medium-severity issue of no cost monitoring.
# It defines a billing budget and alert thresholds to prevent unexpected costs.

resource "google_billing_budget" "monthly_budget" {
  billing_account = var.billing_account # Note: You need to provide your billing account ID
  display_name    = "Stream Lakehouse RAG Monthly Budget"

  amount {
    specified_amount {
      currency_code = "USD"
      units         = "200"  # $200/month budget
    }
  }

  threshold_rules {
    threshold_percent = 0.5  # Alert at 50%
  }
  threshold_rules {
    threshold_percent = 0.9  # Alert at 90%
  }
  threshold_rules {
    threshold_percent = 1.0  # Alert at 100%
  }

  all_updates_rule {
    pubsub_topic = google_pubsub_topic.budget_notifications.id
    schema_version = "1.0"
  }
}

# Topic for budget notifications
resource "google_pubsub_topic" "budget_notifications" {
  name = "budget-notifications"
}
