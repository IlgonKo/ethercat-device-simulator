// Core-only fault injection: no extra public FMU input or reset interface.
#include "drive.hpp"
#include <cassert>
#include <utility>
// The zero-offset drive cannot physically attain before reaching the target
// or coast with a drive fault. Check those feedback combinations in isolation.
static_assert(fkr::homing_bits(false,false,false)==0x0000);
static_assert(fkr::homing_bits(false,true, false)==0x0400);
static_assert(fkr::homing_bits(true, false,false)==0x1000);
static_assert(fkr::homing_bits(true, true, false)==0x1400);
static_assert(fkr::homing_bits(false,false,true )==0x2000);
static_assert(fkr::homing_bits(false,true, true )==0x2400);
static_assert(fkr::homing_bits(true, false,true )==0x2000);
static_assert(fkr::homing_bits(true, true, true )==0x2400);

static void test_homing(double scale) {
 fkr::Drive axis(scale);
 axis.in.mode_request=6;
 axis.initialize();
 auto step=[&](uint16_t command) {
  axis.in.control_word=command;
  axis.step(.002);
  return axis.out.status_word;
 };
 assert((axis.out.status_word&0x3400)==0x0400);
 step(6);step(7);
 assert(step(15)==0x0427);
 assert(step(31)==0x0127);
 assert(step(15)==0x0427); // Cancel without attaining.
 for(int i=0;i<49;++i) assert(step(31)==0x0127);
 for(int i=0;i<60;++i) assert(step(31)==0x9427);
 assert(step(15)==0x8427);
 // Rearm in mode 6. Halt interrupts, retaining B4 cannot restart.
 assert(step(31)==0x0127);
 assert(step(0x11f)==0x0427);
 for(int i=0;i<60;++i) assert(step(31)==0x0427);
 step(15);
 assert(step(31)==0x0127);
 axis.state=fkr::Drive::Fault;
 assert(step(31)==0x2408);
 assert(step(0)==0x2408);
 assert(step(0x80)==0x0440);
}

// TD-009. Inject a fresh Fault before the Step being tested, without
// changing the Controlword history of this drive instance.
static uint16_t command(fkr::Drive& d, uint16_t word) {
 d.in.control_word=word;
 d.step(.002);
 return d.out.status_word & 0x006f;
}

static uint16_t fault_step(fkr::Drive& d, uint16_t word) {
 d.state=fkr::Drive::Fault;
 return command(d,word);
}

static void test_reset_edge(double scale) {
 fkr::Drive d(scale), other(scale);
 d.initialize();
 assert(fault_step(d,0x80)==8); // No previous sample.
 assert(command(d,0x8f)==8);   // Other CW bits are irrelevant.
 assert(command(d,0)==8);
 assert(command(d,0x8f)==0x40);
 // Keep B7 high for 120 ms in total, with a new Fault every 2 ms.
 for(int i=1;i<60;++i) assert(fault_step(d,0x80)==8);
 assert(command(d,0)==8);
 assert(command(d,0x80)==0x40);

 // The second drive is Low while d is High. Neither can rearm the other.
 assert(fault_step(other,0)==8);
 assert(fault_step(d,0x80)==8);
 assert(command(other,0x80)==0x40);
 assert(command(d,0)==8);
 assert(fault_step(other,0x80)==8);
 assert(command(d,0x80)==0x40);
 // Consume an edge outside Fault. A subsequent Fault must stay latched.
 assert(command(d,0)==0x40);
 assert(command(d,0x80)==0x40);
 assert(fault_step(d,0x80)==8);

 fkr::Drive sequence(scale);
 for(auto pair:{std::pair<int,int>{0,8},{1,0x40},{1,8},{1,8},{0,8},{1,0x40}})
  assert(fault_step(sequence,pair.first<<7)==pair.second);
}

static void test_reset_does_not_replay(double scale) {
 // Interrupt PP, PV, Jog and Homing. Keep the old set-point / start bits
 // during preparation. Only a new command may initiate motion.
 for(int mode : {1,3,-3,6}) {
  fkr::Drive d(scale);
  d.in.mode_request=6;
  d.initialize();
  for(int cw : {6,7,15}) command(d,cw);
  for(int i=0;i<50;++i) command(d,0x1f);
  assert(d.out.status_word==0x9427);
  command(d,15);
  d.in.mode_request=mode;
  command(d,15);
  d.in.target_position=.05;
  if(mode==3) d.in.target_velocity=.05;
  const int start=mode==3 ? 0 : 0x10;
  for(int i=0;i<10;++i) command(d,15|start);
  assert(d.out.status_word&0x0100);
  const double stopped=d.out.actual_position;
  assert(fault_step(d,15|start)==8);
  assert(command(d,0x8f|start)==0x40);
  assert(command(d,15|start)==0x40);
  assert(command(d,6|start)==0x21);
  assert(command(d,7|start)==0x23);
  for(int i=0;i<60;++i) {
   assert(command(d,15|start)==0x27);
   assert(d.out.actual_position==stopped && d.out.actual_velocity==0);
   assert(!(d.out.status_word & 0x1100));
  }
  d.in.target_velocity=0;
  command(d,15);
  if(mode==3) d.in.target_velocity=.05;
  command(d,15|start);
  assert(d.out.status_word & 0x0100);
 }
}

int main(){
 for(double scale:{1.,3.14159265358979323846/180.}){
  if(!fkr::legacy_v1) {
   test_homing(scale);
   test_reset_edge(scale);
   test_reset_does_not_replay(scale);
  }
  // Every UInt16 command without Fault Reset must retain an injected Fault,
  // including Disable Voltage, Shutdown, Switch On, Enable, Halt and mode bits.
  for(unsigned word=0;word<=0xffff;++word){
   fkr::Drive faulted(scale);
   fault_step(faulted,0); // Observe Low before testing each possible edge.
   fkr::Drive held(scale);
   command(held,0x80);
   assert(fault_step(held,word)==(fkr::legacy_v1 && (word&0x80) ? 0x40 : 8));
   faulted.in.control_word=static_cast<uint16_t>(word);faulted.step(.008);
   assert(faulted.out.actual_velocity==0 && faulted.out.actual_position==0);
   if(word&0x80) {
    assert(faulted.state==fkr::Drive::Disabled);
    assert((faulted.out.status_word&0x6f)==0x40);
   } else {
    assert(faulted.state==fkr::Drive::Fault);
    assert((faulted.out.status_word&0x6f)==8);
   }
  }
  // Reset never bypasses the existing preparation/explicit Enable sequence.
  fkr::Drive ready(scale);ready.state=fkr::Drive::Fault;
  for(auto command:{std::pair<int,int>{0,8},{0x80,0x40},{0,0x40},{15,0x40},
                    {6,0x21},{7,0x23},{15,0x27},{7,0x23},{6,0x21},{0,0x40}}){
   ready.in.control_word=command.first;ready.step(.008);
   assert((ready.out.status_word&0x6f)==command.second);
  }
  fkr::Drive d(scale);d.in.mode_request=6;d.initialize();
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  d.in.control_word=0x1f;for(int i=0;i<13;++i)d.step(.008);
  assert(d.out.status_word&0x8000);
  d.in.control_word=15;d.in.mode_request=3;d.step(.008);
  d.in.target_velocity=.1*scale;for(int i=0;i<20;++i)d.step(.008);
  d.state=fkr::Drive::Fault;d.step(.008);
  assert((d.out.status_word&0x6f)==8 && d.out.actual_velocity==0);
  double position=d.out.actual_position;
  for(int cw:{0,6,7,15,0x100,0x1f,0,0}){
   d.in.control_word=cw;d.step(.008);
   assert((d.out.status_word&0x6f)==8);
   assert(d.out.actual_position==position && d.out.actual_velocity==0);
   assert(d.out.status_word&0x8000);
  }
  d.in.control_word=0x80;d.step(.008);
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  assert(d.out.actual_position==position && (d.out.status_word&0x8000));
  d.in.control_word=0;d.step(.008);d.in.mode_request=6;
  for(int cw:{6,7,15}){d.in.control_word=cw;d.step(.008);}
  d.in.control_word=0x1f;d.step(.008);d.state=fkr::Drive::Fault;
  for(int i=0;i<20;++i)d.step(.008);
  assert(!(d.out.status_word&0x8000));
 }
}
