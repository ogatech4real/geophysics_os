import assert from "node:assert/strict";
import test from "node:test";
import { workflowExecutionEnabled } from "../src/lib/workflows/execution-gate.ts";

function db(result) {
  return { from(table) {
    assert.equal(table, "workflow_execution_gate");
    return {select(columns) {
      assert.equal(columns,"enabled");
      return {eq(column,value) {
        assert.equal(column,"singleton"); assert.equal(value,true);
        return {single:async () => result};
      }};
    }};
  }};
}

test("only an explicit enabled singleton authorizes the UI and API", async () => {
  assert.equal(await workflowExecutionEnabled(db({data:{enabled:true},error:null})),true);
  for (const result of [
    {data:{enabled:false},error:null},
    {data:null,error:null},
    {data:{enabled:"true"},error:null},
    {data:{enabled:true},error:{code:"unexpected"}},
    {data:null,error:{code:"42P01"}},
  ]) assert.equal(await workflowExecutionEnabled(db(result)),false);
  assert.equal(await workflowExecutionEnabled({from() { throw Error("offline"); }}),false);
});
