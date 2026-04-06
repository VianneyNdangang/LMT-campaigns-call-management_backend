from django.utils.translation import gettext_lazy as _

ROLE_ADMIN = "ADMIN"
ROLE_MANAGER = "MANAGER"
ROLE_USER = "USER"

class Form:
    ROLE_ADMIN = ROLE_ADMIN
    ROLE_MANAGER = ROLE_MANAGER
    ROLE_USER = ROLE_USER
    
    ROLES = [
        (ROLE_ADMIN, _("Administrator")),
	    (ROLE_MANAGER, _("Manager")),
        (ROLE_USER, _("User")),
    ]
        

    