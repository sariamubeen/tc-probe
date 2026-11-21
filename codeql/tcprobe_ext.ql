/**
 * tc-probe extension of the artifact's type_annotations_js.ql (Troppmann et al., ASE 2024).
 * Copied next to TA_model.qll so it uses the artifact's definitions unchanged.
 * A parameter counts as "checked (ext)" if it is checked by the paper's definition
 * (TA::FunctionParam.get_matching_TC) OR it, or a property read of it, flows by local
 * data flow into an argument of a schema-validator call (pre-registered list below).
 * A call counts only in files that import the validator's module, which keeps
 * JSON.parse and unrelated .parse/.validate/.is methods out.
 */
import javascript
import TA_model as TA

string validatorModule() {
  result = ["zod", "ajv", "joi", "@hapi/joi", "yup", "superstruct", "io-ts", "typia"]
}

predicate importsValidator(File f, string m) {
  m = validatorModule() and
  (
    exists(ImportDeclaration i | i.getFile() = f and i.getImportedPath().getValue() = m)
    or
    exists(CallExpr r |
      r.getFile() = f and r.getCalleeName() = "require" and r.getArgument(0).getStringValue() = m
    )
  )
}

string validatorMethod(string m) {
  m = "zod" and result = ["parse", "safeParse", "parseAsync", "safeParseAsync"]
  or
  m = "ajv" and result = "validate"
  or
  m = ["joi", "@hapi/joi"] and result = ["validate", "validateAsync", "attempt", "assert"]
  or
  m = "yup" and result = ["validate", "validateSync", "isValid", "isValidSync"]
  or
  m = "superstruct" and result = ["assert", "is", "create", "validate"]
  or
  m = "io-ts" and result = ["decode", "is"]
  or
  m = "typia" and result = ["assert", "is", "validate", "assertEquals", "equals", "validateEquals"]
}

class ValidatorCall extends CallExpr {
  ValidatorCall() {
    exists(string m | importsValidator(this.getFile(), m) |
      this.getCalleeName() = validatorMethod(m) and
      not this.(MethodCallExpr).getReceiver().(VarAccess).getName() = "JSON"
    )
    or
    // ajv compiled validator: const v = ajv.compile(schema); v(data)
    importsValidator(this.getFile(), "ajv") and
    exists(DataFlow::MethodCallNode comp |
      comp.getMethodName() = "compile" and comp.flowsToExpr(this.getCallee())
    )
  }
}

predicate validatorChecked(TA::FunctionParam p) {
  exists(ValidatorCall c |
    p.get_DF_Node().flowsTo(c.getAnArgument().flow()) or
    p.get_DF_Node().getAPropertyRead().flowsTo(c.getAnArgument().flow())
  )
}

predicate checkedExt(TA::FunctionParam p) { exists(p.get_matching_TC()) or validatorChecked(p) }

predicate funCheckedExt(TA::FunctionDeclInProject f) {
  exists(f.getParamTC()) or exists(TA::FunctionParam p | p = f.getAParameter() and validatorChecked(p))
}

from
  int par_total, int par_ann, int tc_ann, int tc_unann, int val_ann, int val_unann, int tc_ann_ext,
  int tc_unann_ext, int par_prim_total, int par_prim_tc, int par_prim_tc_ext, int rfs_total,
  int rfs_tc, int rfs_tc_ext, int trans_total, int trans_tc, int trans_tc_ext, int validator_calls,
  int validator_files
where
  par_total = count(TA::FunctionParam p) and
  par_ann = count(TA::FunctionParam p | p.isAnnotated()) and
  tc_ann = count(TA::FunctionParam p | p.isAnnotated() and exists(p.get_matching_TC())) and
  tc_unann = count(TA::FunctionParam p | not p.isAnnotated() and exists(p.get_matching_TC())) and
  val_ann = count(TA::FunctionParam p | p.isAnnotated() and validatorChecked(p)) and
  val_unann = count(TA::FunctionParam p | not p.isAnnotated() and validatorChecked(p)) and
  tc_ann_ext = count(TA::FunctionParam p | p.isAnnotated() and checkedExt(p)) and
  tc_unann_ext = count(TA::FunctionParam p | not p.isAnnotated() and checkedExt(p)) and
  par_prim_total = count(TA::FunctionParam p | p.isAnnotatedPrimitive()) and
  par_prim_tc = count(TA::FunctionParam p | p.isAnnotatedPrimitive() and exists(p.get_matching_TC())) and
  par_prim_tc_ext = count(TA::FunctionParam p | p.isAnnotatedPrimitive() and checkedExt(p)) and
  rfs_total = count(TA::FunctionDeclInProject f | f.hasRemoteFlowFromAPI()) and
  rfs_tc = count(TA::FunctionDeclInProject f | f.hasRemoteFlowFromAPI() and exists(f.getParamTC())) and
  rfs_tc_ext = count(TA::FunctionDeclInProject f | f.hasRemoteFlowFromAPI() and funCheckedExt(f)) and
  trans_total = count(TA::GHTransitionFunction f) and
  trans_tc = count(TA::GHTransitionFunction f | exists(f.getParamTC())) and
  trans_tc_ext = count(TA::GHTransitionFunction f | funCheckedExt(f)) and
  validator_calls = count(ValidatorCall c | c.getFile() instanceof TA::ProjectFile) and
  validator_files = count(TA::ProjectFile f | importsValidator(f, _))
select par_total, par_ann, tc_ann, tc_unann, val_ann, val_unann, tc_ann_ext, tc_unann_ext,
  par_prim_total, par_prim_tc, par_prim_tc_ext, rfs_total, rfs_tc, rfs_tc_ext, trans_total, trans_tc,
  trans_tc_ext, validator_calls, validator_files
