from .forward import build_forward

def run_inversion(dataset:dict, config:dict)->dict:
    _=build_forward(config)
    return {'model':{'placeholder':True},'metrics':{'misfit':None},'notes':'inversion placeholder'}
