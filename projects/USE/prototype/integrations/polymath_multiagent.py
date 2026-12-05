def observations_from_synthesis(synthesis):
    out=[]
    for report in synthesis.reports:
        for i,finding in enumerate(report.findings):out.append({'kind':'agent.finding','observation_id':f'{report.agent}:{report.skill}:{i}','agent':report.agent,'skill':report.skill,'content':finding,'elapsed_seconds':report.seconds,'epistemic_status':'OBSERVATION_ONLY','promotion_requires_evidence':True})
    return out
