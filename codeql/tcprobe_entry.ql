/**
 * tc-probe entry-point validation query (third query; runs next to the artifact's
 * type_annotations_js.ql and tcprobe_ext.ql, which stay unchanged).
 *
 * Pre-registered definitions, fixed before any run on real repositories:
 *
 * Nest parameter: a TA::FunctionParam with a decorator call named Body, Query or Param.
 * Nest primitive parameter: a Nest parameter that is TA isAnnotatedPrimitive (the
 *   Listing 4 pattern). ValidationPipe never validates these (toValidate() skips String,
 *   Number, Boolean), so they are counted separately.
 * DTO parameter: a Nest parameter whose type annotation names a class declared in the
 *   project. It is validated (E1) if that class has a member decorated with a
 *   class-validator decorator (name matching CV_DECORATOR below) and the project contains
 *   `new ValidationPipe(...)` or a `UsePipes` decorator.
 * Upstream-validated parameter (E2): parameter i of function f such that some call of f
 *   passes, as argument i, the result of a ValidatorCall (TcprobeValidators.qll), or a
 *   property read up to two levels deep of that result, by local data flow.
 * checked (all): paper definition OR in-function validator (tcprobe_ext.ql) OR E1 OR E2.
 *
 * Known limits: names are matched, not resolved; interprocedural flow beyond one call
 * edge is not followed; express-validator chains and decorator validation outside Nest
 * are not counted.
 */
import javascript
import TA_model as TA
import TcprobeValidators

string cvDecorator() {
  result =
    "(Is[A-Z][A-Za-z]*|Min|Max|Length|MinLength|MaxLength|Matches|Contains|NotContains|Equals|NotEquals|ValidateNested|ValidateIf|ArrayMinSize|ArrayMaxSize|ArrayNotEmpty|ArrayUnique|Allow)"
}

string decoratorName(Decorator d) {
  result = d.getExpression().(CallExpr).getCalleeName()
  or
  result = d.getExpression().(Identifier).getName()
}

predicate isNestParam(TA::FunctionParam p) {
  decoratorName(p.getADecorator()) = ["Body", "Query", "Param"]
}

predicate projectHasValidationPipe() {
  exists(NewExpr ne | ne.getCalleeName() = "ValidationPipe" and ne.getFile() instanceof TA::ProjectFile)
  or
  exists(Decorator d | decoratorName(d) = "UsePipes" and d.getFile() instanceof TA::ProjectFile)
}

ClassDefinition dtoClass(TA::FunctionParam p) {
  isNestParam(p) and
  result.getFile() instanceof TA::ProjectFile and
  p.getTypeAnnotation().toString() = result.getName()
}

predicate dtoHasRules(ClassDefinition c) {
  decoratorName(c.getAMember().getADecorator()).regexpMatch(cvDecorator())
}

predicate entryDto(TA::FunctionParam p) {
  dtoHasRules(dtoClass(p)) and projectHasValidationPipe()
}

DataFlow::SourceNode validatorResult() { result = any(ValidatorCall c).flow() }

DataFlow::SourceNode validatedValue() {
  result = validatorResult()
  or
  result = validatorResult().getAPropertyRead()
  or
  result = validatorResult().getAPropertyRead().getAPropertyRead()
}

predicate entryUpstream(TA::FunctionParam p) {
  exists(Function f, int i, DataFlow::InvokeNode call |
    p = f.getParameter(i) and
    call.getACallee() = f and
    validatedValue().flowsTo(call.getArgument(i))
  )
}

predicate checkedAll(TA::FunctionParam p) {
  exists(p.get_matching_TC()) or validatorChecked(p) or entryDto(p) or entryUpstream(p)
}

from
  int par_total, int par_ann, int nest_params, int nest_prim_params, int nest_prim_tc,
  int dto_params, int dto_params_rules, int validation_pipe, int entry_dto_ann, int entry_up_ann,
  int entry_up_unann, int tc_ann_all, int tc_unann_all, int par_prim_tc_all
where
  par_total = count(TA::FunctionParam p) and
  par_ann = count(TA::FunctionParam p | p.isAnnotated()) and
  nest_params = count(TA::FunctionParam p | isNestParam(p)) and
  nest_prim_params = count(TA::FunctionParam p | isNestParam(p) and p.isAnnotatedPrimitive()) and
  nest_prim_tc = count(TA::FunctionParam p | isNestParam(p) and p.isAnnotatedPrimitive() and exists(p.get_matching_TC())) and
  dto_params = count(TA::FunctionParam p | exists(dtoClass(p))) and
  dto_params_rules = count(TA::FunctionParam p | dtoHasRules(dtoClass(p))) and
  (if projectHasValidationPipe() then validation_pipe = 1 else validation_pipe = 0) and
  entry_dto_ann = count(TA::FunctionParam p | p.isAnnotated() and entryDto(p)) and
  entry_up_ann = count(TA::FunctionParam p | p.isAnnotated() and entryUpstream(p)) and
  entry_up_unann = count(TA::FunctionParam p | not p.isAnnotated() and entryUpstream(p)) and
  tc_ann_all = count(TA::FunctionParam p | p.isAnnotated() and checkedAll(p)) and
  tc_unann_all = count(TA::FunctionParam p | not p.isAnnotated() and checkedAll(p)) and
  par_prim_tc_all = count(TA::FunctionParam p | p.isAnnotatedPrimitive() and checkedAll(p))
select par_total, par_ann, nest_params, nest_prim_params, nest_prim_tc, dto_params, dto_params_rules,
  validation_pipe, entry_dto_ann, entry_up_ann, entry_up_unann, tc_ann_all, tc_unann_all,
  par_prim_tc_all
