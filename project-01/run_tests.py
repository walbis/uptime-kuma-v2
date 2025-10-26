#!/usr/bin/env python3
"""
Complete test suite for OpenShift Monitor Creator
Tüm testleri çalıştırır
"""

import sys
from test_csv import test_csv_reading
from test_connection import test_connection

def run_all_tests():
    """Tüm testleri çalıştır"""
    print("=" * 60)
    print("🧪 OpenShift Monitor Creator - Test Suite")
    print("=" * 60)
    
    tests = [
        ("CSV File Reading", test_csv_reading),
        ("Uptime Kuma Connection", test_connection)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n🔄 Running test: {test_name}")
        print("-" * 40)
        
        try:
            result = test_func()
            results[test_name] = result
            
            if result:
                print(f"✅ {test_name}: PASSED")
            else:
                print(f"❌ {test_name}: FAILED")
                
        except Exception as e:
            print(f"❌ {test_name}: ERROR - {e}")
            results[test_name] = False
    
    # Test sonuçlarını özetle
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    
    passed = sum(results.values())
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:30} : {status}")
    
    print("-" * 60)
    print(f"Total tests: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {total - passed}")
    print(f"Success rate: {(passed/total)*100:.1f}%")
    
    if passed == total:
        print("\n🎉 All tests passed! Ready to run the main script.")
        print("\n🚀 Next step: Run 'python ocp_monitor_creator.py'")
        return True
    else:
        print("\n⚠️ Some tests failed. Please fix the issues before running the main script.")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)