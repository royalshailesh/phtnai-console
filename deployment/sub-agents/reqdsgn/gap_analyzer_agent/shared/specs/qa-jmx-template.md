# JMX Template Reference

Complete JMeter JMX file structure for API test automation.

## Full JMX Structure

```xml
<?xml version="1.0" encoding="UTF-8"?>
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="{Microservice} API Tests">
      <boolProp name="TestPlan.functional_mode">false</boolProp>
      <boolProp name="TestPlan.serialize_threadgroups">false</boolProp>
      <stringProp name="TestPlan.comments"></stringProp>
      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments">
        <collectionProp name="Arguments.arguments"/>
      </elementProp>
    </TestPlan>
    <hashTree>
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="API Test Thread Group">
        <intProp name="ThreadGroup.num_threads">1</intProp>
        <intProp name="ThreadGroup.ramp_time">1</intProp>
        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController">
          <stringProp name="LoopController.loops">1</stringProp>
          <boolProp name="LoopController.continue_forever">false</boolProp>
        </elementProp>
      </ThreadGroup>
      <hashTree>
        <!-- HTTP Request Defaults -->
        <ConfigTestElement guiclass="HttpDefaultsGui" testclass="ConfigTestElement" testname="HTTP Request Defaults">
          <stringProp name="HTTPSampler.domain">localhost</stringProp>
          <stringProp name="HTTPSampler.port">8080</stringProp>
          <stringProp name="HTTPSampler.protocol">http</stringProp>
          <stringProp name="HTTPSampler.path"></stringProp>
          <stringProp name="HTTPSampler.concurrentPool">6</stringProp>
          <stringProp name="HTTPSampler.connect_timeout"></stringProp>
          <stringProp name="HTTPSampler.response_timeout"></stringProp>
        </ConfigTestElement>
        <hashTree/>

        <!-- Header Manager -->
        <HeaderManager guiclass="HeaderPanel" testclass="HeaderManager" testname="HTTP Header Manager">
          <collectionProp name="HeaderManager.headers">
            <elementProp name="" elementType="Header">
              <stringProp name="Header.name">Content-Type</stringProp>
              <stringProp name="Header.value">application/json</stringProp>
            </elementProp>
            <elementProp name="" elementType="Header">
              <stringProp name="Header.name">Accept</stringProp>
              <stringProp name="Header.value">application/json</stringProp>
            </elementProp>
          </collectionProp>
        </HeaderManager>
        <hashTree/>

        <!-- ============================================== -->
        <!-- API BLOCK TEMPLATE (repeat for each API)      -->
        <!-- ============================================== -->
        
        <!-- API: {API_NAME} -->
        <GenericController guiclass="LogicControllerGui" testclass="GenericController" testname="{API Display Name}"/>
        <hashTree>
          <!-- Reset counter before While loop -->
          <JSR223Sampler guiclass="TestBeanGUI" testclass="JSR223Sampler" testname="_Reset counter">
            <stringProp name="scriptLanguage">groovy</stringProp>
            <stringProp name="script">vars.put("counter", "");</stringProp>
          </JSR223Sampler>
          <hashTree/>
          
          <!-- Debug after reset -->
          <DebugSampler guiclass="TestBeanGUI" testclass="DebugSampler" testname="After _Reset counter">
            <boolProp name="displayJMeterProperties">false</boolProp>
            <boolProp name="displayJMeterVariables">true</boolProp>
            <boolProp name="displaySystemProperties">false</boolProp>
          </DebugSampler>
          <hashTree/>
          
          <!-- While Controller -->
          <WhileController guiclass="WhileControllerGui" testclass="WhileController" testname="While counter != EOF">
            <stringProp name="WhileController.condition">${__jexl3("${counter}" != "&lt;EOF&gt;",)}</stringProp>
          </WhileController>
          <hashTree>
            <!-- CSV Data Set Config -->
            <CSVDataSet guiclass="TestBeanGUI" testclass="CSVDataSet" testname="CSV Data Set - {api-slug}">
              <stringProp name="filename">data/{METHOD}_{api-slug}.csv</stringProp>
              <stringProp name="fileEncoding">UTF-8</stringProp>
              <stringProp name="variableNames">{EXACT_CSV_HEADER_ROW}</stringProp>
              <boolProp name="ignoreFirstLine">true</boolProp>
              <stringProp name="delimiter">,</stringProp>
              <boolProp name="quotedData">false</boolProp>
              <boolProp name="recycle">false</boolProp>
              <boolProp name="stopThread">false</boolProp>
              <stringProp name="shareMode">shareMode.all</stringProp>
            </CSVDataSet>
            <hashTree/>
            
            <!-- Debug before IF -->
            <DebugSampler guiclass="TestBeanGUI" testclass="DebugSampler" testname="${counter} - In While Before IF">
              <boolProp name="displayJMeterVariables">true</boolProp>
            </DebugSampler>
            <hashTree/>
            
            <!-- If Controller -->
            <IfController guiclass="IfControllerPanel" testclass="IfController" testname="If counter != EOF">
              <stringProp name="IfController.condition">${__jexl3("${counter}" != "&lt;EOF&gt;",)}</stringProp>
              <boolProp name="IfController.evaluateAll">false</boolProp>
            </IfController>
            <hashTree>
              <!-- Debug inside IF -->
              <DebugSampler guiclass="TestBeanGUI" testclass="DebugSampler" testname="${counter} - In IF">
                <boolProp name="displayJMeterVariables">true</boolProp>
              </DebugSampler>
              <hashTree/>
              
              <!-- HTTP Sampler - GET variant -->
              <HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="{METHOD} /{api-slug}">
                <stringProp name="HTTPSampler.path">${path}</stringProp>
                <stringProp name="HTTPSampler.method">{METHOD}</stringProp>
                <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
                <boolProp name="HTTPSampler.auto_redirects">false</boolProp>
                <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
                <boolProp name="HTTPSampler.postBodyRaw">false</boolProp>
              </HTTPSamplerProxy>
              <hashTree>
                <!-- Response Assertion - Status Code -->
                <ResponseAssertion guiclass="AssertionGui" testclass="ResponseAssertion" testname="Status Code Assertion">
                  <collectionProp name="Asserion.test_strings">
                    <stringProp name="0">${expected_status}</stringProp>
                  </collectionProp>
                  <stringProp name="Assertion.test_field">Assertion.response_code</stringProp>
                  <boolProp name="Assertion.assume_success">false</boolProp>
                  <intProp name="Assertion.test_type">8</intProp>
                </ResponseAssertion>
                <hashTree/>
                
                <!-- JSONPath Assertions (one per field) -->
                <JSONPathAssertion guiclass="JSONPathAssertionGui" testclass="JSONPathAssertion" testname="{field} Assertion">
                  <stringProp name="JSON_PATH">${{field}_jsonPath}</stringProp>
                  <stringProp name="EXPECTED_VALUE">${{field}_value}</stringProp>
                  <boolProp name="JSONVALIDATION">true</boolProp>
                  <boolProp name="EXPECT_NULL">false</boolProp>
                  <boolProp name="INVERT">false</boolProp>
                  <boolProp name="ISREGEX">true</boolProp>
                </JSONPathAssertion>
                <hashTree/>
              </hashTree>
            </hashTree>
            
            <!-- Debug after IF -->
            <DebugSampler guiclass="TestBeanGUI" testclass="DebugSampler" testname="${counter} - After IF">
              <boolProp name="displayJMeterVariables">true</boolProp>
            </DebugSampler>
            <hashTree/>
            
            <!-- Post Processor -->
            <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="Log Counter">
              <stringProp name="scriptLanguage">groovy</stringProp>
              <stringProp name="script">
if (vars.get("counter") == "&lt;EOF&gt;") {
    vars.put("X", "STOP");
} else {
    log.info("counter = " + vars.get("counter"));
}
              </stringProp>
            </JSR223PostProcessor>
            <hashTree/>
            
            <!-- Constant Timer -->
            <ConstantTimer guiclass="ConstantTimerGui" testclass="ConstantTimer" testname="Delay">
              <stringProp name="ConstantTimer.delay">300</stringProp>
            </ConstantTimer>
            <hashTree/>
          </hashTree>
          
          <!-- Debug after While -->
          <DebugSampler guiclass="TestBeanGUI" testclass="DebugSampler" testname="${counter} - After While">
            <boolProp name="displayJMeterVariables">true</boolProp>
          </DebugSampler>
          <hashTree/>
        </hashTree>
        <!-- END API BLOCK -->

        <!-- View Results Tree -->
        <ResultCollector guiclass="ViewResultsFullVisualizer" testclass="ResultCollector" testname="View Results Tree">
          <boolProp name="ResultCollector.error_logging">false</boolProp>
          <objProp>
            <name>saveConfig</name>
            <value class="SampleSaveConfiguration">
              <time>true</time>
              <latency>true</latency>
              <timestamp>true</timestamp>
              <success>true</success>
              <label>true</label>
              <code>true</code>
              <message>true</message>
              <threadName>true</threadName>
              <dataType>true</dataType>
              <encoding>false</encoding>
              <assertions>true</assertions>
              <subresults>true</subresults>
              <responseData>false</responseData>
              <samplerData>false</samplerData>
              <xml>false</xml>
              <fieldNames>true</fieldNames>
              <responseHeaders>false</responseHeaders>
              <requestHeaders>false</requestHeaders>
              <responseDataOnError>false</responseDataOnError>
              <saveAssertionResultsFailureMessage>true</saveAssertionResultsFailureMessage>
              <assertionsResultsToSave>0</assertionsResultsToSave>
              <bytes>true</bytes>
              <sentBytes>true</sentBytes>
              <url>true</url>
              <threadCounts>true</threadCounts>
              <idleTime>true</idleTime>
              <connectTime>true</connectTime>
            </value>
          </objProp>
          <stringProp name="filename"></stringProp>
        </ResultCollector>
        <hashTree/>
      </hashTree>
    </hashTree>
  </hashTree>
</jmeterTestPlan>
```

## HTTP Sampler Variants

### GET Request (no body)

```xml
<HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="GET /{api-slug}">
  <stringProp name="HTTPSampler.path">${path}</stringProp>
  <stringProp name="HTTPSampler.method">GET</stringProp>
  <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
  <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
  <boolProp name="HTTPSampler.postBodyRaw">false</boolProp>
</HTTPSamplerProxy>
```

### POST Request (with body)

```xml
<HTTPSamplerProxy guiclass="HttpTestSampleGui" testclass="HTTPSamplerProxy" testname="POST /{api-slug}">
  <stringProp name="HTTPSampler.path">${path}</stringProp>
  <stringProp name="HTTPSampler.method">POST</stringProp>
  <boolProp name="HTTPSampler.follow_redirects">true</boolProp>
  <boolProp name="HTTPSampler.use_keepalive">true</boolProp>
  <boolProp name="HTTPSampler.postBodyRaw">true</boolProp>
  <elementProp name="HTTPsampler.Arguments" elementType="Arguments">
    <collectionProp name="Arguments.arguments">
      <elementProp name="" elementType="HTTPArgument">
        <boolProp name="HTTPArgument.always_encode">false</boolProp>
        <stringProp name="Argument.value">${Req_body}</stringProp>
        <stringProp name="Argument.metadata">=</stringProp>
      </elementProp>
    </collectionProp>
  </elementProp>
</HTTPSamplerProxy>
```

## JSONPath Assertion Patterns

### Exact Value Match

```xml
<JSONPathAssertion testname="user_id Assertion">
  <stringProp name="JSON_PATH">${user_id_jsonPath}</stringProp>
  <stringProp name="EXPECTED_VALUE">${user_id_value}</stringProp>
  <boolProp name="JSONVALIDATION">true</boolProp>
  <boolProp name="ISREGEX">false</boolProp>
</JSONPathAssertion>
```

### Regex Match

```xml
<JSONPathAssertion testname="balance Assertion">
  <stringProp name="JSON_PATH">${balance_jsonPath}</stringProp>
  <stringProp name="EXPECTED_VALUE">${balance_value}</stringProp>
  <boolProp name="JSONVALIDATION">true</boolProp>
  <boolProp name="ISREGEX">true</boolProp>
</JSONPathAssertion>
```

### Conditional Assertion (skip if empty)

Use JSR223 Assertion for conditional logic:

```xml
<JSR223Assertion testname="Conditional {field} Assertion">
  <stringProp name="scriptLanguage">groovy</stringProp>
  <stringProp name="script">
def jsonPath = vars.get("{field}_jsonPath");
def expectedValue = vars.get("{field}_value");

if (jsonPath != null &amp;&amp; !jsonPath.isEmpty() &amp;&amp; expectedValue != null &amp;&amp; !expectedValue.isEmpty()) {
    import com.jayway.jsonpath.JsonPath
    def response = prev.getResponseDataAsString()
    def actualValue = JsonPath.read(response, jsonPath).toString()
    
    if (expectedValue.startsWith("^") || expectedValue.contains(".*")) {
        if (!actualValue.matches(expectedValue)) {
            AssertionResult.setFailure(true)
            AssertionResult.setFailureMessage("Expected regex '${expectedValue}' but got '${actualValue}'")
        }
    } else {
        if (actualValue != expectedValue) {
            AssertionResult.setFailure(true)
            AssertionResult.setFailureMessage("Expected '${expectedValue}' but got '${actualValue}'")
        }
    }
}
  </stringProp>
</JSR223Assertion>
```

## API Block Order

Generate API blocks in this order:
1. Health (`/health`)
2. Ready (`/ready`)
3. Business APIs (alphabetically by api-slug)
