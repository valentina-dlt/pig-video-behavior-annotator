const assert=require("node:assert/strict");
const {stamp,markersFor,groupMarkers}=require("./processing.js");
const mk=(file,time,label="Yes")=>({time,seizureDetected:label,sourceMetadata:{video_file:file}});
const events=[mk("2023-03-02 23-59-00.mp4",45),mk("2023-03-03 00-29-00.mp4",0,"Possible"),mk("2023-03-03 01-59-00.mp4",0),mk("2023-03-03 01-59-00.mp4",5,"No"),mk("bad",1)];
const a=markersFor("17",{state:{events}}),b=markersFor("28",{state:{events}});
assert.equal(a.out.length,3);assert.equal(a.skipped.length,1);
assert.equal(groupMarkers(a.out,60).length,2);
assert.equal(groupMarkers(a.out,1).length,3);
assert.equal(groupMarkers([...a.out,...b.out],60).length,4);
assert.equal(groupMarkers(a.out,60)[0].markers.length,2);
assert.equal(stamp("2023-03-02 23-59-00_watched.mp4"),Date.parse("2023-03-02T23:59:00Z"));
console.log("Grouping, midnight, multiple recordings, pig separation, unresolved timestamp and negative exclusion passed");

const {splitEpisode}=require("./processing.js");
const original={id:"a",pig:"17",animal:"28",markers:[{id:"a",at:100},{id:"b",at:200},{id:"c",at:300}],status:"confirmed",onset:{at:90},offset:{at:150},crop:{x:.1,y:.2,w:.3,h:.4},cropVerified:true,note:"observed"};
const snapshot=JSON.stringify(original);
for(const keep of ["first","second"]){
 const [a,b]=splitEpisode(original,"b",keep),retained=keep==="first"?a:b,fresh=keep==="first"?b:a;
 assert.deepEqual([...a.markers,...b.markers],original.markers);
 assert.equal(a.id,"a");assert.equal(b.id,"b");
 for(const field of ["animal","onset","offset","crop","note"])assert.deepEqual(retained[field],original[field]);
 assert.equal(retained.status,"pending");assert.equal(retained.cropVerified,false);
 assert.equal(retained.splitHistory[0].status,"confirmed");
 assert.equal(fresh.status,"pending");assert.equal(fresh.onset,null);assert.equal(fresh.offset,null);assert.equal(fresh.crop,null);
 assert.equal(JSON.stringify(original),snapshot);
}
assert.throws(()=>splitEpisode(original,"a"));assert.throws(()=>splitEpisode(original,"missing"));
console.log("Split preserves all markers and existing edits on selected episode; both require confirmation");

const {adjacentRecording}=require("./processing.js");const rec=[{base:0,relative:"a"},{base:100,relative:"b"},{base:200,relative:"c"}];assert.equal(adjacentRecording(rec,100,1).relative,"c");assert.equal(adjacentRecording(rec,100,-1).relative,"a");assert.equal(adjacentRecording(rec,200,1),null);assert.throws(()=>adjacentRecording([...rec,{base:200,relative:"d"}],100,1));console.log("Adjacent recording navigation tests passed");
