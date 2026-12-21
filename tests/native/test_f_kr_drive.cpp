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

int main(){
 for(double scale:{1.,3.14159265358979323846/180.}){
  if(!fkr::legacy_v1) test_homing(scale);
  // Every UInt16 command without Fault Reset must retain an injected Fault,
  // including Disable Voltage, Shutdown, Switch On, Enable, Halt and mode bits.
  for(unsigned word=0;word<=0xffff;++word){
   fkr::Drive faulted(scale);faulted.state=fkr::Drive::Fault;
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
  for(auto command:{std::pair<int,int>{0x80,0x40},{0,0x40},{15,0x40},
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
