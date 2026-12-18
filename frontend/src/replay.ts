export type ReplayEvent={seq:number;type:string;stage:string;message:string;gate?:string;candidate?:string;commit_id?:string;agent?:string};
const base=(repair:boolean):ReplayEvent[]=>{
 const e:ReplayEvent[]=[];let n=0;const add=(type:string,stage:string,message:string,x:Partial<ReplayEvent>={})=>e.push({seq:++n,type,stage,message,...x});
 add('requirement.imported','Intake','Requirement imported from the local Confluence fixture.');
 add('agent.created','Plan','Pia is planning the work.',{agent:'Pia'}); add('plan.ready','Plan','Pia prepared two stories and a shared POST /api/compound contract.');
 add('gate.opened','Approve plan','Waiting for the Product owner to approve Pia’s plan.',{gate:'GATE-PLAN'}); add('gate.approved','Approve plan','Plan approved by Product owner.',{gate:'GATE-PLAN'});
 add('build.started','Build','Felix and Bea are building in parallel.'); add('worker.completed','Build','Felix returned the frontend worker commit.',{agent:'Felix',commit_id:'fe-replay-1'}); add('worker.completed','Build','Bea returned the backend worker commit.',{agent:'Bea',commit_id:'be-replay-1'});
 add('candidate.created','Review & test','Candidate CAND-1 assembled from both worker commits.',{candidate:'CAND-1',commit_id:'cand-replay-1'}); add('review.passed','Review & test','Rita completed an independent code review.',{agent:'Rita',candidate:'CAND-1'});
 if(repair){add('test.failed','Review & test','API test failed: annual compounding returned €1,050.00 instead of €1,051.16.',{candidate:'CAND-1'});add('finding.sent','Review & test','The finding was sent back to Bea for a bounded repair.');add('repair.started','Build','Bea is fixing the compounding mistake.');add('candidate.created','Review & test','Fresh candidate CAND-2 assembled after repair.',{candidate:'CAND-2',commit_id:'cand-replay-2'});add('test.passed','Review & test','Fresh API and browser checks passed on CAND-2.',{candidate:'CAND-2'});
 }else add('test.passed','Review & test','API and browser checks passed on CAND-1.',{candidate:'CAND-1'});
 add('gate.opened','Approve merge','Waiting for the Tech lead to approve the current candidate.',{gate:'GATE-MERGE'});add('gate.approved','Approve merge','Merge approved by Tech lead.',{gate:'GATE-MERGE'});add('pr.merged','Merge','Candidate merged to main.',{commit_id:'merge-replay-1'});add('release.deployed','Deploy','Merged commit deployed to the demo environment.');add('deploy.verified','Verify','Verified: €1,051.16 balance / €51.16 interest.');return e;
};
export const buildScript=(repair=false)=>base(repair);
