from django.urls import path
from apps.core.views import health, readiness

urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/ready/", readiness, name="readiness"),
]

from apps.identity import views as identity
from apps.workspaces import views as workspaces
urlpatterns += [
    path("api/v1/auth/csrf/", identity.csrf),
    path("api/v1/auth/login/", identity.sign_in),
    path("api/v1/auth/logout/", identity.sign_out),
    path("api/v1/me/", identity.me),
    path("api/v1/workspaces/", workspaces.list_workspaces),
    path("api/v1/workspaces/<uuid:workspace_id>/", workspaces.workspace_detail),
]
from apps.accounts import views as accounts
urlpatterns += [
    path("api/v1/accounts/", accounts.collection),
    path("api/v1/accounts/<uuid:account_id>/connect/", accounts.connect),
    path("api/v1/accounts/<uuid:account_id>/check/", accounts.check),
    path("api/v1/accounts/<uuid:account_id>/disconnect/", accounts.disconnect),
]
from apps.keys import views as keys
urlpatterns += [
    path("api/v1/accounts/<uuid:account_id>/keys/", keys.collection),
    path("api/v1/keys/<uuid:key_id>/revoke/", keys.revoke),
]
from apps.conversations import views as conversations
from apps.tasks import views as tasks
urlpatterns += [
    path("api/v1/projects/", conversations.projects),
    path("api/v1/conversations/", conversations.collection),
    path("api/v1/conversations/<uuid:conversation_id>/", conversations.detail),
    path("api/v1/tasks/", tasks.collection),
    path("api/v1/tasks/<uuid:task_id>/", tasks.detail),
    path("api/v1/tasks/<uuid:task_id>/events/", tasks.stream),
    path("api/v1/tasks/<uuid:task_id>/cancel/", tasks.cancel),
]
from apps.artifacts import views as artifacts
urlpatterns += [
    path("api/v1/tasks/<uuid:task_id>/artifacts/", artifacts.collection),
    path("api/v1/artifacts/<uuid:artifact_id>/download/", artifacts.download),
    path("api/v1/artifacts/<uuid:artifact_id>/delete/", artifacts.delete),
    path("api/v1/uploads/", artifacts.upload),
]
