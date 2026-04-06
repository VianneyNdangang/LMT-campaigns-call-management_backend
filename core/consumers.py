from channels.generic.websocket import JsonWebsocketConsumer
import json
from asgiref.sync import async_to_sync

from user.models import User

class QuotaConsumer(JsonWebsocketConsumer):
    def connect(self):
        user_pk = self.scope['url_route']['kwargs'].get('user_pk')
        self.user = self.__get_user(user_pk)
      
        if not self.user:
            self.close(code=4003)
            
        service = self.user.services if self.user.services else 'default'
        self.room_group_name = f"chat_{service}"

        async_to_sync(self.channel_layer.group_add)(self.room_group_name, self.channel_name)        

        self.accept()

    def disconnect(self, close_code):
        self.user = None

    def quota_event(self, event):
        self.send_json({
            "msg_type": "new_quota",
            "room": event.get("room"),
            "message": event.get("message"),
            "region": event.get("region"),
            "campaign": event.get("campaign"),
            "quota_percentage": event.get("quota_percentage"),
            "is_quota_exceeded": event.get("is_quota_exceeded"),
        })
    
    def __get_user(self, user_pk):
        return User.objects.filter(id=user_pk, deleted=False).first()
