"""Talk confirmations must return to chat before accepting a new inbound message."""

import json

import pytest
from test_agent_execution_reliability import HOOK_HARNESS, _node

TALK = (
    HOOK_HARNESS
    + r"""
const room='agent:main:nextcloud-account-talk:group:account:room';
const actor='owner';
const fields={title:'Test',description:'Test',due:'2026-12-29',priority:0};
const operation='nextcloud.tasks.create';
const start=(run,prompt,sender=actor,session=room)=>hooks.get('before_prompt_build')(
 {runId:run,prompt,sessionKey:session},{runId:run,sessionKey:session,requesterSenderId:sender});
const call=(run,args=fields,sender=actor,session=room)=>hooks.get('before_tool_call')(
 {runId:run,toolName:groupFor(operation),toolCallId:run,params:{operation,arguments:args}},
 {runId:run,sessionKey:session,requesterSenderId:sender});
await start('request','Bitte Aufgabe erstellen');
const blocked=await call('request');
const presented=await reply('request','Bitte im Interface bestaetigen.');
loaded.testing.acknowledgeTalkApproval({sessionKey:room,text:presented?.payload?.text});
const code=presented?.payload?.text.match(/Freigeben ([a-f0-9]{12})/i)?.[1];
"""
)


def test_talk_returns_action_prompt_without_web_dialog_or_execution():
    data = _node(
        TALK
        + r"""
const revision=await hooks.get('before_agent_finalize')(
 {runId:'request',lastAssistantMessage:'Bitte bestaetigen.'},{runId:'request'});
console.log(JSON.stringify({blocked,presented,code,revision:revision??null,calls:operationCalls()}));
"""
    )
    assert data["blocked"]["block"] is True
    assert "requireApproval" not in data["blocked"]
    assert data["code"]
    assert "Ablehnen " + data["code"] in data["presented"]["payload"]["text"]
    assert "Test" in data["presented"]["payload"]["text"]
    assert data["revision"] is None
    assert data["calls"] == 0


@pytest.mark.parametrize(
    "variant", ["approve", "yes", "deny", "sender", "room", "changed", "expired", "replay"]
)
def test_talk_confirmation_is_bound_and_single_use(variant):
    data = _node(
        TALK
        + r"""
const variant=VARIANT;
if (variant==='expired') now+=11*60_000;
const sender=variant==='sender'?'intruder':actor;
const session=variant==='room'?room+'-other':room;
const text=variant==='yes'?'Ja':(variant==='deny'?'Ablehnen ':'Freigeben ')+code;
await start('confirmation',text,sender,session);
const result=await call('confirmation',variant==='changed'?{...fields,title:'changed'}:fields,sender,session);
if(result.params&&!result.requireApproval&&!result.block)
 await execute(operation,result.params,'confirmation',{sessionKey:session,requesterSenderId:sender});
let replay=null;
if(variant==='replay') {
 await start('replay','Freigeben '+code);
 replay=await call('replay');
}
console.log(JSON.stringify({result,replay,calls:operationCalls(),
 answer:await reply('confirmation','Erledigt.')}));
""".replace("VARIANT", json.dumps(variant))
    )
    if variant in {"approve", "yes", "replay"}:
        assert data["calls"] == 1
        assert "requireApproval" not in data["result"]
        if variant == "replay":
            assert data["replay"]["block"]
    else:
        assert data["calls"] == 0
        assert data["result"]["block"]


@pytest.mark.parametrize("reply_text,expected_calls", [("Ja", 0), ("code", 1)])
def test_sensitive_talk_action_requires_explicit_code(reply_text, expected_calls):
    harness = TALK.replace(
        "const fields={title:'Test',description:'Test',due:'2026-12-29',priority:0};",
        "const fields={uid:'test-uid',expected_title:'Test'};",
    ).replace("const operation='nextcloud.tasks.create';", "const operation='nextcloud.tasks.update';")
    harness = harness.replace("Bitte Aufgabe erstellen", "Bitte Aufgabe Test abschließen")
    data = _node(
        harness
        + r"""
await start('confirmation',TEXT==='code'?'Freigeben '+code:TEXT);
const result=await call('confirmation');
if(result.params&&!result.requireApproval&&!result.block)
 await execute(operation,result.params,'confirmation',{sessionKey:room,requesterSenderId:actor});
console.log(JSON.stringify({result,calls:operationCalls()}));
""".replace("TEXT", json.dumps(reply_text))
    )
    assert data["calls"] == expected_calls
    assert "requireApproval" not in data["result"]


def test_talk_denial_revokes_pending_action():
    data = _node(
        TALK
        + r"""
await start('denied','Ablehnen '+code);
const answer=await reply('denied','Erledigt.');
await start('later','Freigeben '+code);
const result=await call('later');
console.log(JSON.stringify({answer,result,calls:operationCalls()}));
"""
    )
    assert "abgelehnt" in data["answer"]["payload"]["text"]
    assert data["result"]["block"]
    assert data["calls"] == 0


def test_talk_ambiguous_yes_does_not_authorize_two_actions():
    data = _node(
        TALK
        + r"""
await start('request2','Bitte Aufgabe erstellen');
await call('request2',{...fields,title:'Other'});
const second=await reply('request2','Bitte bestaetigen.');
loaded.testing.acknowledgeTalkApproval({sessionKey:room,text:second?.payload?.text});
await start('ambiguous','Ja');
const ambiguous=await call('ambiguous');
await start('exact','Freigeben '+code);
const exact=await call('exact');
if(exact.params&&!exact.requireApproval&&!exact.block)
 await execute(operation,exact.params,'exact',{sessionKey:room,requesterSenderId:actor});
console.log(JSON.stringify({ambiguous,exact,calls:operationCalls()}));
"""
    )
    assert data["ambiguous"]["block"]
    assert data["calls"] == 1


def test_talk_does_not_accept_confirmation_before_preview_is_shown():
    harness = TALK[: TALK.index("const presented=")]
    data = _node(
        harness
        + r"""
await start('early','Ja');
const result=await call('early');
console.log(JSON.stringify({result,calls:operationCalls()}));
"""
    )
    assert data["result"]["block"]
    assert data["calls"] == 0


def test_talk_policy_change_invalidates_confirmation():
    data = _node(
        TALK
        + r"""
readerResult={returncode:0,stdout:JSON.stringify({mode:'active',binding:{
 account_id:'changed',owner_user_id:'owner',generation:'new',policy_revision:'new'}}),stderr:''};
await start('confirmation','Freigeben '+code);
const result=await call('confirmation');
console.log(JSON.stringify({result,calls:operationCalls()}));
"""
    )
    assert data["result"]["block"]
    assert data["calls"] == 0


def test_non_nextcloud_sensitive_action_uses_same_talk_approval_binding():
    harness = TALK.replace(
        "const fields={title:'Test',description:'Test',due:'2026-12-29',priority:0};",
        "const fields={};",
    ).replace("const operation='nextcloud.tasks.create';", "const operation='assistant.jobs.off';")
    harness = harness.replace("Bitte Aufgabe erstellen", "Bitte Hintergrundjobs ausschalten")
    data = _node(
        harness
        + r"""
await start('confirmation','Freigeben '+code);
const result=await call('confirmation');
if(result.params&&!result.requireApproval&&!result.block)
 await execute(operation,result.params,'confirmation',{sessionKey:room,requesterSenderId:actor});
console.log(JSON.stringify({blocked,result,calls:operationCalls()}));
"""
    )
    assert data["blocked"]["block"]
    assert "requireApproval" not in data["result"]
    assert data["calls"] == 1


@pytest.mark.parametrize("reply_text", ["Ja", "code"])
def test_account_talk_failed_delivery_cannot_authorize(reply_text):
    harness = TALK.replace(
        "loaded.testing.acknowledgeTalkApproval({sessionKey:room,text:presented?.payload?.text});",
        "",
    )
    data = _node(
        harness
        + r"""
await start('confirmation',TEXT==='code'?'Freigeben '+code:TEXT);
const result=await call('confirmation');
console.log(JSON.stringify({result,calls:operationCalls()}));
""".replace("TEXT", json.dumps(reply_text))
    )
    assert data["result"]["block"]
    assert data["calls"] == 0


@pytest.mark.parametrize("reply_text,allowed", [("Ja", False), ("code", True)])
def test_bot_talk_requires_code_knowledge_after_complete_preview(reply_text, allowed):
    harness = TALK.replace(
        "agent:main:nextcloud-account-talk:group:account:room", "agent:main:nextcloud-talk:group:account:room"
    ).replace(
        "loaded.testing.acknowledgeTalkApproval({sessionKey:room,text:presented?.payload?.text});",
        "",
    )
    data = _node(
        harness
        + r"""
await start('confirmation',TEXT==='code'?'Freigeben '+code:TEXT);
const result=await call('confirmation');
console.log(JSON.stringify({result,calls:operationCalls()}));
""".replace("TEXT", json.dumps(reply_text))
    )
    assert ("params" in data["result"]) is allowed
    assert "requireApproval" not in data["result"]


def test_talk_preserves_completed_work_and_preview_step():
    harness = TALK.replace(
        "const fields={title:'Test',description:'Test',due:'2026-12-29',priority:0};",
        "const fields={folder:'Inbox',message_id:'1',expected_subject:'Trip',"
        "preview_digest:'a'.repeat(64),candidate_id:'second'};",
    ).replace(
        "const operation='nextcloud.tasks.create';", "const operation='nextcloud.calendar.from-mail-create';"
    )
    harness = harness.replace(
        "await start('request','Bitte Aufgabe erstellen');",
        """await start('request',
 'Trage Hin- und Rueckflug aus der Mail als zwei Termine in meinen Kalender ein');
Object.assign(obligationByRun.get('request'),{current_step:'execute-one',step_index:5,
 status:'open',terminal_state:null,last_error:'',target_count:2,completed_targets:1,
 tool_calls:4,write_operations:['nextcloud.calendar.from-mail-create'],write_digests:['first'],
 postconditions_verified:1});""",
    )
    data = _node(
        harness
        + r"""
await start('confirmation','Freigeben '+code);
const result=await call('confirmation');
console.log(JSON.stringify({result,state:obligationByRun.get('confirmation')}));
"""
    )
    assert "params" in data["result"]
    assert data["state"]["completed_targets"] == 1
    assert data["state"]["current_step"] == "execute-one"
    assert data["state"]["write_digests"] == ["first"]
    assert data["state"]["tool_calls"] == 4
    assert data["state"]["turn_id"] == "confirmation"


@pytest.mark.parametrize("fail_second_chunk", [False, True])
def test_channel_acknowledges_only_fully_delivered_previews(fail_second_chunk):
    data = _node(
        r"""
import {dispatchTalkMessage} from './docker/openclaw-personal-assistant-plugin/nextcloud-account-talk.js';
const delivered=[]; let sends=0;
const worker={request:async(op)=>{
 if(op==='send'&&++sends===2&&FAIL) throw Error('send-failed'); return {};
}};
const core={
 routing:{resolveAgentRoute:()=>({sessionKey:'bound-room',agentId:'main'})},
 session:{resolveStorePath:()=>'/fixture',recordInboundSession:()=>{}},
 text:{chunkMarkdownText:()=>['part one','part two']},
 reply:{finalizeInboundContext:p=>p,dispatchReplyWithBufferedBlockDispatcher:()=>{}},
 inbound:{dispatchReply:async p=>{await p.delivery.deliver({text:'complete preview'});}},
};
let error=null;
try { await dispatchTalkMessage({core,worker,ctx:{cfg:{},getStatus:()=>({}),setStatus:()=>{}},
 message:{account:'a',room:'room',id:1,sender_id:'owner',text:'request',timestamp:1},
 onReplyDelivered:message=>delivered.push(message)}); }
catch(e) { error=e.message; }
console.log(JSON.stringify({delivered,error,sends}));
""".replace("FAIL", json.dumps(fail_second_chunk))
    )
    assert data["sends"] == 2
    if fail_second_chunk:
        assert data["delivered"] == []
        assert data["error"] == "talk-dispatch-uncertain"
    else:
        assert data["delivered"] == [{"sessionKey": "bound-room", "text": "complete preview"}]
        assert data["error"] is None


def test_multi_target_continuation_stages_new_approval_without_reusing_old_grant():
    harness = TALK.replace(
        "const blocked=await call('request');",
        "obligationByRun.get('request').target_count=2;\nconst blocked=await call('request');",
    )
    data = _node(
        harness
        + r"""
await start('confirmation','Freigeben '+code);
const first=await call('confirmation');
await execute(operation,first.params,'confirmation',{sessionKey:room,requesterSenderId:actor});
const duplicate=await call('confirmation');
const next=await call('confirmation',{...fields,title:'Second'});
const preview=await reply('confirmation','Bitte bestaetigen.');
loaded.testing.acknowledgeTalkApproval({sessionKey:room,text:preview?.payload?.text});
const secondCode=preview?.payload?.text.match(/Freigeben ([a-f0-9]{12})/i)?.[1];
const before=operationCalls();
await start('second','Freigeben '+secondCode);
const second=await call('second',{...fields,title:'Second'});
if(second.params&&!second.block)
 await execute(operation,second.params,'second',{sessionKey:room,requesterSenderId:actor});
console.log(JSON.stringify({duplicate,next,before,secondCode,calls:operationCalls(),
 state:obligationByRun.get('second')}));
"""
    )
    assert data["duplicate"]["block"]
    assert "nextcloud-chat-approval-required" in data["next"]["blockReason"]
    assert "params" not in data["next"]
    assert data["before"] == 1
    assert data["secondCode"]
    assert data["calls"] == 2
    assert data["state"]["completed_targets"] == 2
    assert data["state"]["terminal_state"] == "completed"
