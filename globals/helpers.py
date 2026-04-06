import random
import string


class Helpers:
    @staticmethod
    #Génère un code aléatoire de lettres et chiffres pour le token
    def generate_random_code(length=33):
        characters = string.ascii_letters + string.digits
        return ''.join(random.choice(characters) for _ in range(length))

    @staticmethod
    #Formate les erreurs de formulaire en une structure JSON claire
    def format_form_errors_response(errors):
        formatted_errors = {}
        for field, error_list in errors.items():
            if isinstance(error_list, list):
                formatted_errors[field] = error_list
            else:
                formatted_errors[field] = [str(error_list)]
        return {'errors': formatted_errors}


