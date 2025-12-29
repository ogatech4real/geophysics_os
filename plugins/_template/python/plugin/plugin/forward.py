class ForwardOperator:
    def predict(self, model:dict, survey:dict)->dict:
        return {'predicted':[],'notes':'physics solver placeholder'}

def build_forward(config:dict)->ForwardOperator:
    return ForwardOperator()
